# Deployment Information

## Public URL
_[https://your-agent.up.railway.app]_  ← điền URL thật sau khi deploy

## Platform
_[Railway / Render / Cloud Run]_

## Biến môi trường đã đặt
| Biến | Giá trị | Ghi chú |
|------|---------|---------|
| `PORT` | (platform tự cấp) | app lắng nghe `${PORT}` |
| `ENVIRONMENT` | `production` | |
| `AGENT_API_KEY` | _(secret — không ghi giá trị vào đây)_ | đặt ở dashboard |
| `REDIS_URL` | `redis://...` | Redis add-on / service |
| `RATE_LIMIT_PER_MINUTE` | `10` | |
| `DAILY_BUDGET_USD` | `1.0` | |

## Lệnh test (4 lệnh CP6 — đổi URL và KEY)

### 1. Health check → 200
```bash
curl https://your-agent.up.railway.app/health
# Expected: {"status":"ok","environment":"production"}
```

### 2. Readiness → 200
```bash
curl https://your-agent.up.railway.app/ready
# Expected: {"ready":true}
```

### 3. `/ask` KHÔNG có key → 401
```bash
curl -i -X POST https://your-agent.up.railway.app/ask \
  -H "Content-Type: application/json" \
  -d '{"question":"What is deployment?"}'
# Expected: HTTP/1.1 401 Unauthorized
```

### 4. `/ask` CÓ key đúng → 200
```bash
curl -X POST https://your-agent.up.railway.app/ask \
  -H "X-API-Key: YOUR_KEY" \
  -H "Content-Type: application/json" \
  -d '{"question":"What is deployment?"}'
# Expected: 200 + {"question":...,"answer":...,"cost_usd":...}
```

### (tuỳ chọn) Rate limit → 429
```bash
for i in $(seq 1 15); do
  curl -s -o /dev/null -w "%{http_code} " -X POST \
    https://your-agent.up.railway.app/ask \
    -H "X-API-Key: YOUR_KEY" -H "Content-Type: application/json" \
    -d '{"question":"test"}'
done; echo
# Expected: 200 ...(10 lần)... rồi 429
```

## Kiểm tra tự động với script chấm
```bash
cd 06-lab-complete
python check_production_ready.py --public-url https://your-agent.up.railway.app
```

## Screenshots
- `screenshots/dashboard.png` — dashboard deploy của platform
- `screenshots/running.png` — service đang chạy
- `screenshots/test.png` — kết quả curl /health + /ask
