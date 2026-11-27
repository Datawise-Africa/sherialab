"""Low-overhead timing of Django view/middleware work (not SSE stream duration)."""
from time import perf_counter


class RequestTimingMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        started = perf_counter()
        response = self.get_response(request)
        elapsed_ms = (perf_counter() - started) * 1000
        response['Server-Timing'] = f'django;dur={elapsed_ms:.2f}'
        return response
