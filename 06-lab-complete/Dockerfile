# ============================================================
# Multi-stage production Dockerfile (tiêu chí 1 + 11 + 12)
#   • builder: cài dependencies  → runtime: chỉ copy kết quả
#   • base slim, user non-root, HEALTHCHECK, < 500 MB
#   • uvicorn là PID 1 (exec form) → nhận SIGTERM khi `docker stop`
#   • lắng nghe theo biến PORT (mặc định 8000)
# ============================================================
FROM python:3.11-slim AS builder

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt


FROM python:3.11-slim AS runtime

WORKDIR /app

# Copy dependencies đã cài từ stage builder
COPY --from=builder /install /usr/local

# Copy chỉ code cần chạy
COPY app ./app
COPY utils ./utils

# User non-root
RUN useradd --create-home --uid 1000 appuser && chown -R appuser:appuser /app
USER appuser

ENV PORT=8000 \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD python -c "import os,sys,urllib.request; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:'+os.getenv('PORT','8000')+'/health', timeout=2).status==200 else 1)"

# exec form qua sh -c để biến ${PORT} được mở rộng mà uvicorn vẫn là PID 1
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 2"]
