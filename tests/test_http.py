import io
import json
import urllib.error

import pytest

from arabic_book_meta.http import HttpClient, NotFound, SourceUnavailable


class FakeResponse(io.BytesIO):
    def __init__(self, body=b"{}", headers=None):
        super().__init__(body)
        self.headers = headers or {}

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False


def http_error(code, body=b"{}", headers=None):
    return urllib.error.HTTPError("https://x.test/", code, "err", headers or {}, io.BytesIO(body))


def test_rate_limiter_spaces_requests_per_host():
    waits = []
    clock = [0.0]

    def sleeper(seconds):
        waits.append(seconds)
        clock[0] += seconds

    client = HttpClient(intervals={"example.org": 1.0}, sleeper=sleeper, clock=lambda: clock[0])
    client._limiter.wait("example.org", sleeper, lambda: clock[0])
    clock[0] += 0.25
    client._limiter.wait("example.org", sleeper, lambda: clock[0])
    assert waits == [pytest.approx(0.75)]


def test_different_hosts_do_not_wait_for_each_other():
    waits = []
    clock = [0.0]
    client = HttpClient(intervals={"a.test": 1.0, "b.test": 1.0}, sleeper=waits.append, clock=lambda: clock[0])
    client._limiter.wait("a.test", waits.append, lambda: clock[0])
    client._limiter.wait("b.test", waits.append, lambda: clock[0])
    assert waits == []


def test_retries_once_on_429_then_succeeds(monkeypatch):
    calls = {"n": 0}

    def fake_urlopen(request, timeout=None):
        calls["n"] += 1
        if calls["n"] == 1:
            raise http_error(429, b'{"error":{"message":"slow down"}}', {"Retry-After": "0"})
        return FakeResponse(b'{"ok": true}')

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    client = HttpClient(sleeper=lambda s: None)
    assert client.get_json("https://x.test/", source="t") == {"ok": True}
    assert calls["n"] == 2


def test_daily_quota_is_permanent_and_not_retried(monkeypatch):
    calls = {"n": 0}

    def fake_urlopen(request, timeout=None):
        calls["n"] += 1
        raise http_error(
            429,
            json.dumps({"error": {"message": "Quota exceeded ... Queries per day"}}).encode(),
        )

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    client = HttpClient(sleeper=lambda s: None)
    with pytest.raises(SourceUnavailable) as excinfo:
        client.get_json("https://x.test/", source="google_books")
    assert excinfo.value.permanent is True
    assert excinfo.value.status == 429
    assert calls["n"] == 1


def test_404_raises_not_found(monkeypatch):
    monkeypatch.setattr(
        "urllib.request.urlopen",
        lambda request, timeout=None: (_ for _ in ()).throw(http_error(404, b"nope")),
    )
    client = HttpClient(sleeper=lambda s: None)
    with pytest.raises(NotFound):
        client.get_json("https://x.test/", source="openlibrary")


def test_network_error_becomes_source_unavailable(monkeypatch):
    monkeypatch.setattr(
        "urllib.request.urlopen",
        lambda request, timeout=None: (_ for _ in ()).throw(
            urllib.error.URLError("connection refused")
        ),
    )
    client = HttpClient(sleeper=lambda s: None)
    with pytest.raises(SourceUnavailable):
        client.get_json("https://x.test/", source="t")


def test_exists_checks_content_length(monkeypatch):
    monkeypatch.setattr(
        "urllib.request.urlopen",
        lambda request, timeout=None, **kw: FakeResponse(b"img", {"Content-Length": "40000"}),
    )
    assert HttpClient(sleeper=lambda s: None).exists("https://covers.test/x.jpg") is True
