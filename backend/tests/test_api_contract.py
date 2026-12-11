import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    # 测试环境不落库种子账号
    monkeypatch.setattr("app.main.seed_users", lambda: None)
    with TestClient(app) as test_client:
        yield test_client


def assert_envelope(body: dict) -> None:
    assert set(body) == {"code", "message", "data"}
    assert isinstance(body["code"], int)


def test_health_uses_envelope(client: TestClient) -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    body = response.json()
    assert_envelope(body)
    assert body["code"] == 0
    assert body["message"] == "success"
    assert body["data"] == {"status": "ok", "env": "dev"}


def test_unknown_route_uses_envelope(client: TestClient) -> None:
    response = client.get("/api/v1/unknown")

    assert response.status_code == 404
    body = response.json()
    assert_envelope(body)
    assert body["code"] == 11001
    assert body["data"] is None


def test_unversioned_path_is_not_found(client: TestClient) -> None:
    response = client.get("/api/health")

    assert response.status_code == 404
    assert response.json()["code"] == 11001


def test_method_not_allowed_uses_envelope(client: TestClient) -> None:
    response = client.post("/api/v1/health")

    assert response.status_code == 405
    body = response.json()
    assert_envelope(body)
    assert body["code"] == 11002


def test_validation_error_uses_envelope(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={"username": "x"},
    )

    assert response.status_code == 422
    body = response.json()
    assert_envelope(body)
    assert body["code"] == 10000
    assert isinstance(body["data"]["errors"], list)


def test_auth_required_uses_envelope(client: TestClient) -> None:
    response = client.get("/api/v1/auth/session")

    assert response.status_code == 401
    body = response.json()
    assert_envelope(body)
    assert body["code"] == 20001
    assert body["data"] is None


def test_logout_returns_envelope_with_null_data(client: TestClient) -> None:
    response = client.post("/api/v1/auth/logout")

    assert response.status_code == 200
    body = response.json()
    assert_envelope(body)
    assert body["code"] == 0
    assert body["data"] is None
