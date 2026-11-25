"""
Config — 12-Factor: mọi cấu hình đọc từ biến môi trường.

Tiêu chí 9: đọc từ env, có default hợp lý khi chạy local, KHÔNG hard-code secret.
"""
import os
from dataclasses import dataclass, field


def _get_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        return default


def _get_float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        return default


@dataclass
class Settings:
    # Platform (Railway/Render) cấp PORT; local mặc định 8000
    port: int = field(default_factory=lambda: _get_int("PORT", 8000))
    environment: str = field(default_factory=lambda: os.getenv("ENVIRONMENT", "development"))
    app_name: str = field(default_factory=lambda: os.getenv("APP_NAME", "production-ai-agent"))

    # Secret — đọc từ env, không có giá trị mặc định là secret thật
    agent_api_key: str = field(default_factory=lambda: os.getenv("AGENT_API_KEY", ""))

    # Redis cho rate limit + cost guard (state dùng chung giữa các worker/instance)
    redis_url: str = field(default_factory=lambda: os.getenv("REDIS_URL", "redis://localhost:6379/0"))

    # Giới hạn request mỗi API key / 60s
    rate_limit_per_minute: int = field(default_factory=lambda: _get_int("RATE_LIMIT_PER_MINUTE", 10))

    # Budget — ưu tiên DAILY_BUDGET_USD, fallback MONTHLY_BUDGET_USD
    daily_budget_usd: float = field(
        default_factory=lambda: _get_float(
            "DAILY_BUDGET_USD", _get_float("MONTHLY_BUDGET_USD", 1.0)
        )
    )


settings = Settings()
