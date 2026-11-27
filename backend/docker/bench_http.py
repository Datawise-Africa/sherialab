#!/usr/bin/env python3
"""Dependency-free, local-only API benchmark. Not a production load tester."""
import argparse
import math
import statistics
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import urlopen


def run_one(url, timeout):
    start = time.perf_counter()
    try:
        with urlopen(url, timeout=timeout) as result:
            body = result.read()
            return (time.perf_counter() - start) * 1000, result.status, len(body)
    except (HTTPError, URLError, TimeoutError, OSError) as exc:
        status = getattr(exc, 'code', 0)
        return (time.perf_counter() - start) * 1000, status, 0


def percentile(sorted_values, pct):
    return sorted_values[min(len(sorted_values) - 1, math.ceil(pct * len(sorted_values)) - 1)]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('url', help='Local URL (for example http://localhost:8000/api/chatbot/stats/)')
    parser.add_argument('--requests', type=int, default=40)
    parser.add_argument('--concurrency', type=int, default=4)
    parser.add_argument('--warmup', type=int, default=5)
    parser.add_argument('--timeout', type=float, default=15)
    args = parser.parse_args()
    parsed = urlparse(args.url)
    if parsed.hostname not in ('localhost', '127.0.0.1', '::1'):
        parser.error('This benchmark intentionally accepts LOCALHOST only.')
    if args.requests < 1 or args.concurrency < 1:
        parser.error('requests and concurrency must be positive')
    for _ in range(args.warmup):
        run_one(args.url, args.timeout)
    start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=args.concurrency) as pool:
        results = list(pool.map(lambda _: run_one(args.url, args.timeout), range(args.requests)))
    elapsed = time.perf_counter() - start
    timings = sorted(row[0] for row in results)
    statuses = {}
    for _, status, _ in results:
        statuses[status] = statuses.get(status, 0) + 1
    print(f'URL: {args.url}')
    print(f'Requests: {len(results)}, concurrency: {args.concurrency}, status counts: {statuses}')
    print(f'min={timings[0]:.1f}ms p50={percentile(timings,.5):.1f}ms p95={percentile(timings,.95):.1f}ms '
          f'p99={percentile(timings,.99):.1f}ms mean={statistics.mean(timings):.1f}ms')
    print(f'throughput={len(results)/elapsed:.1f} req/s, elapsed={elapsed:.1f}s, '
          f'mean_response_bytes={statistics.mean(row[2] for row in results):.0f}')


if __name__ == '__main__':
    main()
