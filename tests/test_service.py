from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

SERVICE_DIR = Path(__file__).resolve().parents[1] / "service"
sys.path.insert(0, str(SERVICE_DIR))

import main  # noqa: E402


@pytest.fixture()
def client() -> TestClient:
    main.failure_mode = "none"
    main.FAILURES.set(0)
    return TestClient(main.app)


def test_health_and_readiness_endpoints(client: TestClient) -> None:
    assert client.get("/healthz").json() == {"status": "ok"}
    assert client.get("/readyz").json() == {"status": "ready"}


def test_root_identifies_service(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["service"] == "sentinels-demo-service"


def test_demo_controls_disabled_without_token(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("DEMO_TOKEN", raising=False)
    response = client.post(
        "/admin/failure/errors",
        headers={"X-Demo-Token": "local-demo"},
    )
    assert response.status_code == 503


def test_demo_controls_reject_invalid_token(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DEMO_TOKEN", "test-secret")
    response = client.post(
        "/admin/failure/errors",
        headers={"X-Demo-Token": "wrong-token"},
    )
    assert response.status_code == 403


def test_demo_controls_accept_valid_token(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DEMO_TOKEN", "test-secret")
    response = client.post(
        "/admin/failure/latency",
        headers={"X-Demo-Token": "test-secret"},
    )
    assert response.status_code == 200
    assert response.json() == {"failure_mode": "latency"}
    assert main.FAILURES._value.get() == 2


def test_demo_controls_reject_unknown_mode(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DEMO_TOKEN", "test-secret")
    response = client.post(
        "/admin/failure/not-a-mode",
        headers={"X-Demo-Token": "test-secret"},
    )
    assert response.status_code == 422
