# Deployment Information

## Public URL
https://k5-l3a-day14-buixuanthanh-2a202603521.onrender.com

## Platform
**Render** (Web Service, instance **Free**, runtime **Docker**) + **Render Key Value** (Redis-compatible, instance Free, cùng region).

- Repo: deploy tự động từ GitHub, nhánh `main` (commit `8f05897` lúc kiểm tra)
- Root Directory: `06-lab-complete` → build bằng `06-lab-complete/Dockerfile` (multi-stage, `python:3.11-slim`)
- Health Check Path: `/health`
- Ghi chú: ban đầu định dùng Railway (`railway.toml` vẫn giữ trong repo) nhưng Railway yêu cầu gói trả phí, nên chuyển sang gói Free của Render. Instance Free tự "ngủ" sau ~15 phút không có request; request đầu tiên sau đó có thể chậm khoảng 30–50 giây.

## Biến môi trường đã đặt
| Biến | Giá trị | Ghi chú |
|------|---------|---------|
| `PORT` | do Render cấp (`10000`) | app lắng nghe `${PORT}` trong `CMD` của Dockerfile |
| `ENVIRONMENT` | `production` | |
| `AGENT_API_KEY` | _(secret — không ghi giá trị ở đây)_ | đặt trong tab Environment của Render |
| `REDIS_URL` | Internal Key Value URL (`redis://red-...:6379`) | Render Key Value cùng region |
| `RATE_LIMIT_PER_MINUTE` | mặc định `10` | không đặt → dùng default trong `config.py` |
| `DAILY_BUDGET_USD` | mặc định `1.0` | không đặt → dùng default trong `config.py` |

## Kết quả test (2026-11-26, Windows PowerShell)

> Trong PowerShell 5.1 phải gọi `curl.exe` (không phải `curl`), và gửi JSON qua file vì PowerShell cắt chuỗi JSON có dấu cách.

```powershell
$URL = "https://k5-l3a-day14-buixuanthanh-2a202603521.onrender.com"
$KEY = "<AGENT_API_KEY>"
'{"question":"What is deployment?"}' | Out-File -Encoding ascii body.json
```

### 1. Health check → 200
```text
> curl.exe $URL/health
{"status":"ok","environment":"production"}
```

### 2. Readiness (Redis đã kết nối) → 200
```text
> curl.exe $URL/ready
{"ready":true}
```
(Trước khi thêm `REDIS_URL`, endpoint này trả `{"ready":false,"reason":"redis unavailable"}` với HTTP 503.)

### 3. `/ask` KHÔNG có key → 401
```text
> curl.exe -i -X POST "$URL/ask" -H "Content-Type: application/json" -d "@body.json"
HTTP/1.1 401 Unauthorized
x-render-origin-server: uvicorn
...
{"detail":"Invalid or missing X-API-Key"}
```

### 4. `/ask` CÓ key đúng → 200
```text
> curl.exe -X POST "$URL/ask" -H "X-API-Key: $KEY" -H "Content-Type: application/json" -d "@body.json"
{"question":"What is deployment?","answer":"Deployment là quá trình đưa code từ máy bạn lên server để người khác dùng được.","cost_usd":1.2e-05}
```

### (tuỳ chọn) Rate limit → 429
```powershell
1..15 | ForEach-Object { curl.exe -s -o NUL -w "%{http_code} " -X POST "$URL/ask" -H "X-API-Key: $KEY" -H "Content-Type: application/json" -d "@body.json" }
# Expected: 200 ... (10 lần) rồi 429
```

## Kiểm tra tự động với script chấm
```powershell
cd 06-lab-complete
python check_production_ready.py --public-url https://k5-l3a-day14-buixuanthanh-2a202603521.onrender.com
```

## Screenshots
- `screenshots/dashboard.png` — dashboard Render (web service + Key Value)
- `screenshots/running.png` — trang Deploys: "Deploy succeeded | Live", log JSON
- `screenshots/test.png` — kết quả curl `/health`, `/ready`, `/ask` (401 và 200)
