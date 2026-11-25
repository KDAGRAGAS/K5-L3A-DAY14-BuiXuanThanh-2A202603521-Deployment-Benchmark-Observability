"""
Kết nối Redis dùng chung cho rate limiter và cost guard.

  • Đọc REDIS_URL từ config
  • App vẫn KHỞI ĐỘNG ĐƯỢC khi Redis chưa sẵn sàng (không ping lúc import — client lazy)
  • redis_healthy() dùng cho GET /ready: Redis không kết nối được → False
"""
import redis

from app.config import settings

_client = None


def get_client():
    """Tạo client một lần (lazy). Không mở kết nối cho tới khi dùng lệnh thật."""
    global _client
    if _client is None:
        _client = redis.from_url(
            settings.redis_url,
            decode_responses=True,
            socket_connect_timeout=1,
            socket_timeout=1,
        )
    return _client


def redis_healthy() -> bool:
    """PING Redis; lỗi kết nối → False (không raise để /health vẫn sống)."""
    try:
        return bool(get_client().ping())
    except Exception:
        return False
