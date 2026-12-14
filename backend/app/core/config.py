"""全局配置：统一从环境变量/.env 读取，并对生产环境做安全校验。"""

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
    # 单次生成总时长上限：超时落 failed / timeout
    chat_max_duration_seconds: int = 180
    # chat_runs 保留天数，启动清理时删除更早的记录
    chat_runs_retention_days: int = 30
    # 请求体大小上限（字节），默认 1MB
    chat_max_request_bytes: int = 1_048_576

    # ---- 媒体接入与案例分析（人脸鉴伪 P1） ----
    # 本地数据目录：媒体文件与产物都放在这里，数据库只存内部 URI
    data_dir: str = "data"
    media_dir: str = "data/media"
    artifact_dir: str = "data/artifacts"
    max_image_bytes: int = 10_485_760
    max_image_pixels: int = 40_000_000
    max_video_bytes: int = 209_715_200
    max_video_duration_s: int = 180
    media_retention_days: int = 7

    # 算法 1：fake 用于权重接入前的契约联调；http 走独立推理服务
    algo_a_mode: str = "fake"
    algo_a_endpoint: str = "http://127.0.0.1:9001"
    algo_a_version: str = "v1.0.0"
    # CPU 首次推理包含 470MB 权重加载，给足超时，避免误判为算法不可用
    algo_a_timeout_s: float = 120
    algo_a_max_failures: int = 3
    algo_a_circuit_cooldown_s: int = 30

    # 判定阈值：单一模型模式更保守
    fake_threshold: float = 0.80
    real_threshold: float = 0.30
    # 进程内任务队列容量，满时返回 429
    case_queue_max_size: int = 100
    case_worker_count: int = 1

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
