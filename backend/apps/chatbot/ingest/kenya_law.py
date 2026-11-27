"""Polite, resumable acquisition helpers for the public Kenya Law website.

This module deliberately uses public document pages. It does not bypass
authentication, CAPTCHAs or access controls. The Indigo API URLs embedded in
the pages require credentials and should only be used with an issued token.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
import random
import re
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen


KENYA_LAW_BASE = "https://new.kenyalaw.org"
LEGISLATION_INDEX = f"{KENYA_LAW_BASE}/legislation/"
DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
_EXPRESSION = re.compile(r"^(/akn/ke/act/.+?)/eng@(\d{4}-\d{2}-\d{2})/?$")


@dataclass(frozen=True)
class DiscoveredSource:
    source_id: str
    title: str
    work_uri: str
    expression_uri: str
    expression_date: str
    instrument_type: str
    web_url: str
    html_url: str
    pdf_url: str

    def to_dict(self) -> dict:
        return asdict(self)


def slugify(value: str) -> str:
    value = re.sub(r"[^a-z0-9]+", "-", value.casefold()).strip("-")
    return value[:100] or "legal-instrument"


def infer_instrument_type(title: str, work_uri: str) -> str:
    lowered = title.casefold()
    if "rules" in lowered:
        return "rules"
    if "regulations" in lowered:
        return "regulations"
    if "code" in lowered:
        return "code"
    if lowered.endswith(" act") or " act," in lowered:
        return "act"
    if "/ln/" in work_uri:
        return "legal_notice"
    return "other"


class _LegislationLinkParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links: list[tuple[str, str]] = []
        self._href = ""
        self._text: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self._href = dict(attrs).get("href", "")
            self._text = []

    def handle_data(self, data):
        if self._href:
            self._text.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self._href:
            self.links.append((self._href, " ".join("".join(self._text).split())))
            self._href = ""
            self._text = []


class KenyaLawClient:
    """HTTP client with a browser-compatible profile, pacing and retries."""

    def __init__(self, *, user_agent: str = DEFAULT_USER_AGENT,
                 min_interval: float = 1.0, timeout: int = 120, retries: int = 4):
        self.user_agent = user_agent
        self.min_interval = max(0.0, min_interval)
        self.timeout = timeout
        self.retries = max(0, retries)
        self._last_request = 0.0

    def _headers(self, accept: str) -> dict[str, str]:
        return {
            "User-Agent": self.user_agent,
            "Accept": accept,
            "Accept-Language": "en-KE,en;q=0.9",
            "Referer": LEGISLATION_INDEX,
            "Cache-Control": "no-cache",
        }

    def _pace(self) -> None:
        remaining = self.min_interval - (time.monotonic() - self._last_request)
        if remaining > 0:
            time.sleep(remaining)

    def fetch(self, url: str, *, accept: str = "*/*"):
        parsed = urlparse(url)
        if parsed.scheme != "https" or parsed.netloc != "new.kenyalaw.org":
            raise ValueError(f"Refusing non-Kenya-Law URL: {url}")
        for attempt in range(self.retries + 1):
            self._pace()
            try:
                response = urlopen(
                    Request(url, headers=self._headers(accept)), timeout=self.timeout
                )
                self._last_request = time.monotonic()
                return response
            except HTTPError as exc:
                self._last_request = time.monotonic()
                if exc.code not in {408, 425, 429, 500, 502, 503, 504} or attempt >= self.retries:
                    raise
                delay = self._retry_delay(exc, attempt)
            except (TimeoutError, URLError):
                self._last_request = time.monotonic()
                if attempt >= self.retries:
                    raise
                delay = min(30.0, (2 ** attempt) + random.random())
            time.sleep(delay)
        raise RuntimeError("unreachable")

    @staticmethod
    def _retry_delay(exc: HTTPError, attempt: int) -> float:
        value = exc.headers.get("Retry-After")
        if value:
            try:
                return min(120.0, float(value))
            except ValueError:
                try:
                    moment = parsedate_to_datetime(value)
                    return max(0.0, min(120.0, (moment - datetime.now(timezone.utc)).total_seconds()))
                except (TypeError, ValueError):
                    pass
        return min(30.0, (2 ** attempt) + random.random())

    def get_bytes(self, url: str, *, accept: str = "*/*") -> tuple[bytes, dict]:
        with self.fetch(url, accept=accept) as response:
            return response.read(), dict(response.headers.items())

    def discover(self, *, title_contains: str = "", limit: int = 0,
                 max_pages: int = 100) -> list[DiscoveredSource]:
        latest: dict[str, DiscoveredSource] = {}
        needle = title_contains.casefold().strip()
        page_url, visited = LEGISLATION_INDEX, set()
        while page_url and page_url not in visited and len(visited) < max_pages:
            visited.add(page_url)
            payload, _ = self.get_bytes(page_url, accept="text/html,application/xhtml+xml")
            parser = _LegislationLinkParser()
            parser.feed(payload.decode("utf-8", errors="replace"))
            next_url = ""
            for href, title in parser.links:
                if title.casefold() == "next":
                    next_url = urljoin(page_url, href)
                match = _EXPRESSION.match(href.rstrip("/"))
                if not match or not title or (needle and needle not in title.casefold()):
                    continue
                work_uri, expression_date = match.groups()
                expression_uri = f"{work_uri}/eng@{expression_date}"
                item = DiscoveredSource(
                    source_id=f"{slugify(title)}-{sha256(work_uri.encode()).hexdigest()[:8]}",
                    title=title, work_uri=work_uri, expression_uri=expression_uri,
                    expression_date=expression_date,
                    instrument_type=infer_instrument_type(title, work_uri),
                    web_url=urljoin(KENYA_LAW_BASE, expression_uri),
                    html_url=urljoin(KENYA_LAW_BASE, expression_uri),
                    pdf_url=urljoin(KENYA_LAW_BASE, f"{expression_uri}/source.pdf"),
                )
                previous = latest.get(work_uri)
                if previous is None or item.expression_date > previous.expression_date:
                    latest[work_uri] = item
            page_url = next_url
            if limit and len(latest) >= limit and not needle:
                break
        ordered = sorted(latest.values(), key=lambda item: item.title.casefold())
        return ordered[:limit] if limit else ordered

    def download(self, url: str, destination: Path, *, expected_format: str,
                 overwrite: bool = False) -> dict:
        if destination.exists() and not overwrite:
            return {"status": "skipped", "path": str(destination),
                    "sha256": sha256(destination.read_bytes()).hexdigest(),
                    "bytes": destination.stat().st_size}
        accept = ("application/pdf,application/octet-stream;q=0.9,*/*;q=0.8"
                  if expected_format == "pdf" else "text/html,application/xhtml+xml")
        response = self.fetch(url, accept=accept)
        destination.parent.mkdir(parents=True, exist_ok=True)
        digest, size, first = sha256(), 0, b""
        with tempfile.NamedTemporaryFile(dir=destination.parent,
                prefix=f".{destination.name}.", suffix=".part", delete=False) as handle:
            temporary = Path(handle.name)
            try:
                while True:
                    chunk = response.read(1024 * 1024)
                    if not chunk:
                        break
                    if not first:
                        first = chunk[:4096]
                    handle.write(chunk)
                    digest.update(chunk)
                    size += len(chunk)
            finally:
                response.close()
        try:
            if expected_format == "pdf" and not first.startswith(b"%PDF"):
                raise ValueError(f"Kenya Law did not return a PDF for {url}")
            if expected_format == "html" and b"<html" not in first.lower():
                raise ValueError(f"Kenya Law did not return HTML for {url}")
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)
        return {"status": "downloaded", "path": str(destination),
                "sha256": digest.hexdigest(), "bytes": size}


def write_manifest(path: Path, sources: list[DiscoveredSource], *, discovery_url: str) -> None:
    payload = {"schema_version": 1, "source": "Kenya Law",
               "discovery_url": discovery_url,
               "generated_at": datetime.now(timezone.utc).isoformat(),
               "count": len(sources), "sources": [source.to_dict() for source in sources]}
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".part")
    temporary.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def read_manifest(path: Path) -> list[DiscoveredSource]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("schema_version") != 1 or not isinstance(payload.get("sources"), list):
        raise ValueError(f"Unsupported or invalid source manifest: {path}")
    return [DiscoveredSource(**item) for item in payload["sources"]]