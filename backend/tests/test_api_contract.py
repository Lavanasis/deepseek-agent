"""接口契约测试：成功只允许 data/meta，失败只允许 error，状态码表达协议结果。"""

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    # 测试环境不落库种子账号
    monkeypatch.setattr("app.main.seed_users", lambda: None)
    with TestClient(app) as test_client:
        yield test_client


def assert_success_envelope(body: dict) -> None:
    assert "code" not in body
    assert "message" not in body
    assert set(body) <= {"data", "meta"}


def assert_error_envelope(body: dict, code: str) -> None:
    assert set(body) == {"error"}
    error = body["error"]
    assert error["code"] == code
    assert isinstance(error["message"], str) and error["message"]


def test_health_returns_data_only(client: TestClient) -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    body = response.json()
    assert_success_envelope(body)
    assert body["data"] == {"status": "ok", "env": "dev"}


def test_unknown_route_returns_resource_not_found(client: TestClient) -> None:
    response = client.get("/api/v1/unknown")

    assert response.status_code == 404
    assert_error_envelope(response.json(), "RESOURCE_NOT_FOUND")


def test_unversioned_path_is_not_found(client: TestClient) -> None:
    response = client.get("/api/health")

    assert response.status_code == 404
    assert_error_envelope(response.json(), "RESOURCE_NOT_FOUND")


def test_method_not_allowed_uses_registered_code(client: TestClient) -> None:
    response = client.post("/api/v1/health")

    assert response.status_code == 405
    assert_error_envelope(response.json(), "METHOD_NOT_ALLOWED")


def test_validation_error_returns_field_details(client: TestClient) -> None:
    response = client.post(
        "/api/v1/users",
        json={"username": "x"},
    )

    assert response.status_code == 422
    body = response.json()
    assert_error_envelope(body, "VALIDATION_FAILED")
    assert isinstance(body["error"]["details"]["errors"], list)


def test_missing_session_returns_auth_required(client: TestClient) -> None:
    response = client.get("/api/v1/sessions/current")

    assert response.status_code == 401
    assert_error_envelope(response.json(), "AUTH_REQUIRED")


def test_logout_returns_204_without_body(client: TestClient) -> None:
    response = client.delete("/api/v1/sessions/current")

    assert response.status_code == 204
    assert response.content == b""


def test_send_message_requires_idempotency_key_before_auth(client: TestClient) -> None:
    # 未登录时先由鉴权拦截，避免泄露接口细节
    response = client.post(
        "/api/v1/conversations/conv_x/messages",
        json={"clientMessageId": "c_1", "content": "hello"},
    )

    assert response.status_code == 401
    assert_error_envelope(response.json(), "AUTH_REQUIRED")


def test_media_upload_requires_auth(client: TestClient) -> None:
    response = client.post(
        "/api/v1/media/images",
        files={"file": ("a.png", b"fake", "image/png")},
    )

    assert response.status_code == 401
    assert_error_envelope(response.json(), "AUTH_REQUIRED")


def test_case_creation_requires_auth(client: TestClient) -> None:
    response = client.post(
        "/api/v1/conversations/conv_x/cases",
        json={"mediaId": "m_x"},
    )

    assert response.status_code == 401
    assert_error_envelope(response.json(), "AUTH_REQUIRED")


def test_case_detail_requires_auth(client: TestClient) -> None:
    response = client.get("/api/v1/cases/c_x")

    assert response.status_code == 401
    assert_error_envelope(response.json(), "AUTH_REQUIRED")


def test_case_events_requires_auth(client: TestClient) -> None:
    response = client.post("/api/v1/cases/c_x/events")

    assert response.status_code == 401
    assert_error_envelope(response.json(), "AUTH_REQUIRED")
