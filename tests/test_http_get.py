import http.client
import io
import urllib.error

import pytest

from src.loaders import nflverse


def _fake_urlopen(monkeypatch, outcomes):
    calls = []

    def urlopen(req, timeout):
        calls.append(req.full_url)
        outcome = outcomes[len(calls) - 1]
        if isinstance(outcome, Exception):
            raise outcome
        return io.BytesIO(outcome)

    monkeypatch.setattr(nflverse.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(nflverse.time, "sleep", lambda _: None)
    return calls


def _http_error(code):
    return urllib.error.HTTPError("https://example.test", code, "err", None, None)


@pytest.mark.parametrize(
    "error", [_http_error(503), _http_error(429), http.client.IncompleteRead(b"x")]
)
def test_retries_temporary_errors(monkeypatch, error):
    calls = _fake_urlopen(monkeypatch, [error, b"ok"])
    assert nflverse._http_get("https://example.test") == b"ok"
    assert len(calls) == 2


def test_does_not_retry_404(monkeypatch):
    calls = _fake_urlopen(monkeypatch, [_http_error(404)])
    with pytest.raises(urllib.error.HTTPError):
        nflverse._http_get("https://example.test")
    assert len(calls) == 1


def test_gives_up_after_last_attempt(monkeypatch):
    calls = _fake_urlopen(monkeypatch, [_http_error(503)] * 4)
    with pytest.raises(urllib.error.HTTPError):
        nflverse._http_get("https://example.test")
    assert len(calls) == 4
