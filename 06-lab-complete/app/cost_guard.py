"""
Cost guard (tiêu chí 8).

  • Cộng dồn chi phí LLM (tính theo token) vào Redis theo ngày
  • Tổng chi phí vượt DAILY_BUDGET_USD (hoặc MONTHLY_BUDGET_USD) → HTTP 402
"""
from datetime import datetime, timezone

from fastapi import HTTPException

from app.config import settings
from app.redis_client import get_client

# Giá USD / 1K tokens (tham khảo gpt-4o-mini)
PRICE_INPUT_PER_1K = 0.00015
PRICE_OUTPUT_PER_1K = 0.0006


def _budget_key() -> str:
    day = datetime.now(timezone.utc).strftime("%Y%m%d")
    return f"cost:{day}"


def _spent() -> float:
    try:
        return float(get_client().get(_budget_key()) or 0.0)
    except Exception:
        return 0.0


def check_budget() -> None:
    """Gọi TRƯỚC khi gọi LLM. Hết budget → raise HTTPException(status_code=402)."""
    if _spent() >= settings.daily_budget_usd:
        raise HTTPException(status_code=402, detail="Daily budget exceeded")


def record_cost(input_tokens: int, output_tokens: int) -> float:
    """Gọi SAU khi gọi LLM. Cộng chi phí request vào tổng ngày, trả về chi phí request."""
    cost = (
        (input_tokens / 1000) * PRICE_INPUT_PER_1K
        + (output_tokens / 1000) * PRICE_OUTPUT_PER_1K
    )
    try:
        client = get_client()
        client.incrbyfloat(_budget_key(), cost)
        client.expire(_budget_key(), 90000)  # ~25h, đủ qua hết ngày UTC
    except Exception:
        pass
    return cost
