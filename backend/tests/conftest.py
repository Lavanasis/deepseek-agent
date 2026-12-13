"""测试公共配置：只设置环境变量，不连接真实数据库。"""

import os

# 测试不连接真实数据库：仅保证配置校验通过，实际数据访问由 Fake 仓储替代
os.environ.setdefault("APP_ENV", "dev")
os.environ.setdefault("API_PREFIX", "/api/v1")
os.environ.setdefault("COOKIE_SECURE", "false")
os.environ.setdefault(
    "DATABASE_URL", "postgresql+psycopg://test:test@127.0.0.1:5432/test"
)
