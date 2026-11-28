from __future__ import annotations

import sys
from pathlib import Path

import pytest
import requests

SERVICE_DIR = Path(__file__).resolve().parents[1] / "service"
sys.path.insert(0, str(SERVICE_DIR))

import detector  # noqa: E402


class FakeResponse:
    def __init__(self, payload: dict) -> None:
        self.payload = payload

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        return self.payload


class FakeSession:
    def __init__(self, response: FakeResponse) -> None:
        self.response = response
        self.calls: list[dict] = []

    def get(self, url: str, **kwargs: object) -> FakeResponse:
        self.calls.append({"url": url, **kwargs})
        return self.response


def prometheus_payload(value: str) -> dict:
    return {
        "status": "success",
        "data": {"result": [{"value": [1234567890, value]}]},
    }


def test_check_error_rate_returns_prometheus_value(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(detector, "PROMETHEUS_URL", "http://prometheus:9090")
    session = FakeSession(FakeResponse(prometheus_payload("0.37")))

    assert detector.check_error_rate(session) == pytest.approx(0.37)
    assert session.calls[0]["url"] == "http://prometheus:9090/api/v1/query"
    assert session.calls[0]["timeout"] == detector.REQUEST_TIMEOUT_SECONDS


def test_check_error_rate_returns_zero_when_no_series() -> None:
    payload = {"status": "success", "data": {"result": []}}
    assert detector.check_error_rate(FakeSession(FakeResponse(payload))) == 0.0


@pytest.mark.parametrize(
    ("raw_value", "expected"),
    [("-0.2", 0.0), ("1.4", 1.0)],
)
def test_check_error_rate_clamps_ratio(raw_value: str, expected: float) -> None:
    session = FakeSession(FakeResponse(prometheus_payload(raw_value)))
    assert detector.check_error_rate(session) == expected


def test_check_error_rate_rejects_failed_prometheus_query() -> None:
    payload = {"status": "error", "error": "bad query"}
    with pytest.raises(RuntimeError, match="Prometheus query failed"):
        detector.check_error_rate(FakeSession(FakeResponse(payload)))


def test_check_error_rate_propagates_http_errors() -> None:
    class FailedSession:
        def get(self, _url: str, **_kwargs: object) -> FakeResponse:
            raise requests.Timeout("Prometheus timed out")

    with pytest.raises(requests.Timeout):
        detector.check_error_rate(FailedSession())
