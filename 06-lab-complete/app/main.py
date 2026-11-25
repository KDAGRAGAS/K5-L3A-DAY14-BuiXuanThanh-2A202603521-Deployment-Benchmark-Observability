"""
Production AI Agent — Part 6 Final Project

Chạy:  uvicorn app.main:app --workers 2
Chấm:  python check_production_ready.py
"""
import json
import logging
import time
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app.auth import verify_api_key
from app.config import settings
from app.cost_guard import check_budget, record_cost
from app.rate_limiter import check_rate_limit
from app.redis_client import redis_healthy
from utils.mock_llm import ask as llm_ask

# ─────────────────────────────────────────────────────────
# Structured logging (tiêu chí 10) — mỗi dòng log của app là 1 JSON object
# ─────────────────────────────────────────────────────────
logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger("agent")


def log_event(event: str, **fields):
    logger.info(json.dumps({
        "ts": datetime.now(timezone.utc).isoformat(),
        "level": "INFO",
        "service": settings.app_name,
        "env": settings.environment,
        "event": event,
        **fields,
    }, ensure_ascii=False))


# ─────────────────────────────────────────────────────────
# Graceful shutdown (tiêu chí 11) — lifespan; uvicorn tự xử lý SIGTERM,
# không tự đăng ký signal handler để khỏi chặn mất handler của uvicorn.
# ─────────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    log_event("startup", environment=settings.environment, port=settings.port)
    yield
    log_event("shutdown")


app = FastAPI(title="Production AI Agent", lifespan=lifespan)


def _estimate_tokens(text: str) -> int:
    """Ước lượng token ~ 4 ký tự/token."""
    return max(1, len(text) // 4)


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID", uuid.uuid4().hex[:12])
    start = time.perf_counter()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        response.headers["X-Request-ID"] = request_id
        return response
    finally:
        duration_ms = round((time.perf_counter() - start) * 1000, 1)
        route = request.scope.get("route")
        path = route.path if route else request.url.path
        log_event("request", request_id=request_id, method=request.method,
                  path=path, status=status, ms=duration_ms)


# ─────────────────────────────────────────────────────────
# Health & readiness (tiêu chí 4, 5)
# ─────────────────────────────────────────────────────────
@app.get("/health")
def health():
    """Liveness: luôn 200 khi process còn sống, kể cả khi Redis chưa kết nối được."""
    return {"status": "ok", "environment": settings.environment}


@app.get("/ready")
def ready():
    """Readiness: 200 khi Redis OK; 503 khi Redis mất kết nối."""
    if redis_healthy():
        return {"ready": True}
    return JSONResponse(status_code=503, content={"ready": False, "reason": "redis unavailable"})


# ─────────────────────────────────────────────────────────
# /ask — ráp auth (6) + rate limit (7) + cost guard (8)
# ─────────────────────────────────────────────────────────
@app.post("/ask")
def ask(body: AskRequest, api_key: str = Depends(verify_api_key)):
    check_rate_limit(api_key)        # vượt giới hạn → 429
    check_budget()                   # hết budget → 402 (trước khi tốn tiền gọi LLM)

    answer = llm_ask(body.question)

    input_tokens = _estimate_tokens(body.question)
    output_tokens = _estimate_tokens(answer)
    cost = record_cost(input_tokens, output_tokens)

    log_event("llm_call", input_tokens=input_tokens, output_tokens=output_tokens,
              cost_usd=round(cost, 8))

    return {
        "question": body.question,
        "answer": answer,
        "cost_usd": round(cost, 8),
    }
