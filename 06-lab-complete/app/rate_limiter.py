"""
Rate limiting (tiêu chí 7).

  • Mỗi API key tối đa RATE_LIMIT_PER_MINUTE request / 60 giây (sliding window)
  • Vượt giới hạn → HTTP 429 kèm header Retry-After
  • State lưu trong Redis → mọi worker / instance dùng chung, còn sau khi restart agent

Sliding window bằng Redis sorted set: score = timestamp, member = timestamp:uuid.
  ZREMRANGEBYSCORE  bỏ các entry cũ hơn 60s
  ZCARD             đếm số request còn trong cửa sổ
  (nếu chưa vượt)   ZADD + EXPIRE  ghi request hiện tại
"""
import time
import uuid

from fastapi import HTTPException

from app.config import settings
from app.redis_client import get_client

WINDOW_SECONDS = 60


def check_rate_limit(key: str) -> None:
    limit = settings.rate_limit_per_minute
    now = time.time()
    rkey = f"ratelimit:{key}"
    client = get_client()

    # Dọn entry cũ rồi đếm (atomic qua pipeline)
    pipe = client.pipeline()
    pipe.zremrangebyscore(rkey, 0, now - WINDOW_SECONDS)
    pipe.zcard(rkey)
    count = pipe.execute()[1]

    if count >= limit:
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded",
            headers={"Retry-After": str(WINDOW_SECONDS)},
        )

    # Chưa vượt → ghi request hiện tại, set TTL để key tự dọn
    pipe = client.pipeline()
    pipe.zadd(rkey, {f"{now}:{uuid.uuid4().hex}": now})
    pipe.expire(rkey, WINDOW_SECONDS)
    pipe.execute()
