from functools import lru_cache
from typing import Annotated

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """应用配置，统一从环境变量 / .env 读取。"""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "dev"
    host: str = "127.0.0.1"
    port: int = 8000
    api_prefix: str = "/api/v1"

    # 同时用于 CORS 与来源（Origin）校验
    # NoDecode：跳过 pydantic-settings 的 JSON 解析，交给 split_origins 按逗号拆分
    allowed_origins: Annotated[list[str], NoDecode] = ["http://localhost:3000"]
    # 留空表示不启用 CORS，浏览器走同源代理
    cors_origins: Annotated[list[str], NoDecode] = []

    # PostgreSQL 连接串；必填，用户与会话均落库
    database_url: str = ""

    session_cookie_name: str = "session_id"
    session_ttl_days: int = 7
    session_absolute_days: int = 30
    session_touch_interval_seconds: int = 300
    cookie_secure: bool = False
    # 仅部署在可信反向代理（Nginx 等）之后时开启，否则 X-Forwarded-For 可被伪造
    trust_proxy_headers: bool = False

    seed_admin_username: str = "admin"
    seed_admin_password: str = "Admin@123"
    seed_user_username: str = "user"
    seed_user_password: str = "User@123"

    # DeepSeek 接入配置：Key 只允许出现在后端环境变量
    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_chat_model: str = "deepseek-chat"
    deepseek_connect_timeout: float = 10
    deepseek_read_timeout: float = 120
    deepseek_temperature: float = 0.6

    # 对话业务限制
    chat_max_input_chars: int = 4000
    chat_context_message_limit: int = 20
    chat_context_char_budget: int = 24000
    chat_max_tokens: int = 2048
    chat_stale_seconds: int = 120
    chat_rate_limit_per_minute: int = 20
    chat_max_concurrent_streams: int = 2

    @field_validator("allowed_origins", "cors_origins", mode="before")
    @classmethod
    def split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @model_validator(mode="after")
    def validate_production_rules(self) -> "Settings":
        if self.app_env == "prod" and not self.cookie_secure:
            raise ValueError("生产环境必须设置 COOKIE_SECURE=true")
        if "*" in self.cors_origins:
            raise ValueError("CORS_ORIGINS 不允许使用通配符 *")
        if self.app_env == "prod" and not self.deepseek_api_key:
            raise ValueError("生产环境必须设置 DEEPSEEK_API_KEY")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
