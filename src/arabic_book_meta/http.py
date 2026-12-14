"""Small, dependency-free HTTP layer: rate limiting, retries, clear errors."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, Mapping, Optional

__all__ = [
    "HttpClient",
    "SourceError",
    "SourceUnavailable",
    "NotFound",
    "USER_AGENT",
]

USER_AGENT = (
    "arabic-book-meta/0.1 (+https://github.com/romancebasharm-maker/arabic-book-meta)"
)

# Seconds to wait between requests per host. Public catalogues are shared
# resources: these defaults keep a full 10-book run polite.
DEFAULT_INTERVALS = {
    "openlibrary.org": 0.5,
    "covers.openlibrary.org": 0.2,
    "www.googleapis.com": 0.2,
}


class SourceError(Exception):
    """A source answered, but not with something we can use."""

    def __init__(self, source: str, message: str) -> None:
        super().__init__(f"{source}: {message}")
        self.source = source
        self.message = message


class SourceUnavailable(SourceError):
    """A source refused to serve us: quota, rate limit, network or 5xx."""

    def __init__(
        self,
        source: str,
        message: str,
        *,
        status: Optional[int] = None,
        retry_after: Optional[float] = None,
        permanent: bool = False,
    ) -> None:
        super().__init__(source, message)
        self.status = status
        self.retry_after = retry_after
        self.permanent = permanent


class NotFound(SourceError):
    """The source does not know this ISBN."""


class _RateLimiter:
    def __init__(self, intervals: Mapping[str, float]) -> None:
        self._intervals = dict(intervals)
        self._last: Dict[str, float] = {}

    def interval_for(self, host: str) -> float:
        if host in self._intervals:
            return self._intervals[host]
        # Unknown subdomains fall back to the shortest configured interval.
        for known, value in self._intervals.items():
            if host.endswith(known):
                return value
        return 0.2

    def wait(self, host: str, sleeper=time.sleep, clock=time.monotonic) -> None:
        interval = self.interval_for(host)
        last = self._last.get(host)
        if last is not None:
            remaining = interval - (clock() - last)
            if remaining > 0:
                sleeper(remaining)
        self._last[host] = clock()


class HttpClient:
    """Minimal JSON client with a per-host rate limit and bounded retries."""

    def __init__(
        self,
        *,
        timeout: float = 20.0,
        user_agent: str = USER_AGENT,
        intervals: Optional[Mapping[str, float]] = None,
        max_retries: int = 2,
        max_wait: float = 5.0,
        sleeper=time.sleep,
        clock=time.monotonic,
    ) -> None:
        self.timeout = timeout
        self.user_agent = user_agent
        self.max_retries = max_retries
        self.max_wait = max_wait
        self._sleeper = sleeper
        self._clock = clock
        self._limiter = _RateLimiter(intervals or DEFAULT_INTERVALS)
        self.request_count = 0

    # -- low level ---------------------------------------------------------
    def _open(self, url: str, headers: Optional[Mapping[str, str]] = None, method: str = "GET"):
        request_headers = {"User-Agent": self.user_agent, "Accept": "application/json"}
        if headers:
            request_headers.update(headers)
        request = urllib.request.Request(url, headers=request_headers, method=method)
        self._limiter.wait(urllib.parse.urlsplit(url).hostname or "", self._sleeper, self._clock)
        self.request_count += 1
        return urllib.request.urlopen(request, timeout=self.timeout)

    def get_json(
        self,
        url: str,
        *,
        params: Optional[Mapping[str, Any]] = None,
        source: str = "http",
        headers: Optional[Mapping[str, str]] = None,
    ) -> Any:
        if params:
            separator = "&" if "?" in url else "?"
            url = url + separator + urllib.parse.urlencode(params)

        last_error: Optional[SourceUnavailable] = None
        for attempt in range(self.max_retries + 1):
            try:
                with self._open(url, headers=headers) as response:
                    body = response.read()
                try:
                    return json.loads(body.decode("utf-8"))
                except ValueError as exc:
                    raise SourceError(source, f"unreadable JSON from {url}") from exc
            except urllib.error.HTTPError as exc:
                body = b""
                try:
                    body = exc.read()
                except Exception:  # pragma: no cover - body already consumed
                    pass
                if exc.code == 404:
                    raise NotFound(source, f"not found: {url}") from exc
                if exc.code == 429 or exc.code >= 500:
                    message = self._error_message(body) or f"HTTP {exc.code}"
                    permanent = self._is_permanent_quota(body)
                    retry_after = _retry_after(exc.headers.get("Retry-After"))
                    last_error = SourceUnavailable(
                        source,
                        message,
                        status=exc.code,
                        retry_after=retry_after,
                        permanent=permanent,
                    )
                    if permanent or attempt == self.max_retries:
                        raise last_error from exc
                    self._sleeper(min(retry_after or 1.0 * (attempt + 1), self.max_wait))
                    continue
                message = self._error_message(body) or f"HTTP {exc.code}"
                raise SourceError(source, message) from exc
            except urllib.error.URLError as exc:
                last_error = SourceUnavailable(source, f"network error: {exc.reason}")
                if attempt == self.max_retries:
                    raise last_error from exc
                self._sleeper(min(1.0 * (attempt + 1), self.max_wait))
                continue
            except TimeoutError as exc:  # socket timeout
                last_error = SourceUnavailable(source, "request timed out")
                if attempt == self.max_retries:
                    raise last_error from exc
                continue
        raise last_error or SourceUnavailable(source, "request failed")

    def exists(self, url: str, *, source: str = "http") -> bool:
        """True when ``url`` serves a real file (used to verify covers)."""
        for method in ("HEAD", "GET"):
            try:
                with self._open(url, headers={"Accept": "image/*"}, method=method) as response:
                    length = response.headers.get("Content-Length")
                    if length is None or int(length) > 1000:
                        return True
                    return False
            except urllib.error.HTTPError as exc:
                if exc.code in (404, 403, 400):
                    if method == "HEAD":
                        continue
                    return False
                continue
            except urllib.error.URLError:
                return False
        return False

    # -- helpers -----------------------------------------------------------
    @staticmethod
    def _error_message(body: bytes) -> str:
        try:
            payload = json.loads(body.decode("utf-8", "replace"))
        except ValueError:
            return body.decode("utf-8", "replace")[:200].strip()
        if isinstance(payload, dict):
            error = payload.get("error")
            if isinstance(error, dict):
                return str(error.get("message") or error.get("status") or "")[:300]
            if isinstance(error, str):
                return error[:300]
        return ""

    @staticmethod
    def _is_permanent_quota(body: bytes) -> bool:
        text = body.decode("utf-8", "replace").lower()
        return "queries per day" in text or "dailylimitexceeded" in text


def _retry_after(value: Optional[str]) -> Optional[float]:
    if not value:
        return None
    try:
        return float(value)
    except ValueError:
        return None
