"""来源校验（CSRF）与客户端 IP 获取逻辑的单元测试。"""

import pytest
from starlette.requests import Request

from app.core.config import Settings
from app.core.errors import AppError, ErrorCode
from app.deps.auth import client_ip, verify_origin


def make_request(
    method: str = "POST",
    headers: dict[str, str] | None = None,
    client: tuple[str, int] | None = ("203.0.113.9", 54321),
) -> Request:
    raw_headers = [
        (key.lower().encode(), value.encode()) for key, value in (headers or {}).items()
    ]
    scope = {
        "type": "http",
        "method": method,
        "headers": raw_headers,
        "scheme": "http",
        "path": "/",
        "query_string": b"",
        "server": ("testserver", 80),
        "client": client,
    }
    return Request(scope)


def make_settings(**overrides: object) -> Settings:
    overrides.setdefault("app_env", "prod")
    if overrides["app_env"] == "prod":
        # 生产配置校验要求 Secure Cookie 与 DeepSeek Key
        overrides.setdefault("cookie_secure", True)
        overrides.setdefault("deepseek_api_key", "sk-test")
    return Settings(
        _env_file=None,
        allowed_origins=["https://app.example.com"],
        **overrides,
    )


def test_verify_origin_skips_safe_methods():
    request = make_request("GET", {"sec-fetch-site": "cross-site"})

    verify_origin(request, make_settings())


def test_verify_origin_rejects_cross_site_request():
    request = make_request("POST", {"sec-fetch-site": "cross-site"})

    with pytest.raises(AppError) as exc:
        verify_origin(request, make_settings())

    assert exc.value.code is ErrorCode.ORIGIN_NOT_ALLOWED


def test_verify_origin_accepts_whitelisted_origin():
    request = make_request("POST", {"origin": "https://app.example.com"})

    verify_origin(request, make_settings())


def test_verify_origin_falls_back_to_referer():
    request = make_request("POST", {"referer": "https://app.example.com/login"})

    verify_origin(request, make_settings())


def test_verify_origin_rejects_missing_origin_in_prod():
    with pytest.raises(AppError):
        verify_origin(make_request("POST"), make_settings())


def test_verify_origin_allows_missing_origin_in_dev():
    verify_origin(make_request("POST"), make_settings(app_env="dev"))


def test_verify_origin_rejects_unknown_origin():
    request = make_request("POST", {"origin": "https://evil.example.com"})

    with pytest.raises(AppError) as exc:
        verify_origin(request, make_settings())

    assert exc.value.code is ErrorCode.ORIGIN_NOT_ALLOWED


def test_client_ip_ignores_forwarded_header_by_default():
    request = make_request(headers={"x-forwarded-for": "198.51.100.7"})

    assert client_ip(request, make_settings()) == "203.0.113.9"


def test_client_ip_uses_forwarded_header_when_trusted():
    request = make_request(headers={"x-forwarded-for": "198.51.100.7, 10.0.0.1"})

    settings = make_settings(trust_proxy_headers=True)

    assert client_ip(request, settings) == "198.51.100.7"
