# Day 14 Lab — Mission Answers

> **Họ tên:** Bùi Xuân Thành
> **MSSV:** 2A202603521
> **Lớp:** K5-L3A

> Ghi chú: các phần lý thuyết dưới đây là phần trả lời của **chính học viên**. Mục [AI log](#ai-log) cuối file ghi lại mọi lần dùng AI. Số đo Part 7 nằm ở `BENCHMARK_REPORT.md`.

---

## Part 1 — Localhost vs Production

### Exercise 1.1 — Anti-patterns trong `develop/app.py`
Liệt kê các "anti-pattern" của bản localhost (gợi ý: đối chiếu `01-localhost-vs-production/develop/app.py` với `production/app.py`):
1. API key hardcode thẳng trong code → _[điền: hệ quả?]_
2. Không có endpoint `/health` → _[điền]_
3. Debug mode bật cứng → _[điền]_
4. Không xử lý SIGTERM (tắt đột ngột, mất request đang chạy) → _[điền]_
5. Config không đọc từ environment variables → _[điền]_

### Exercise 1.3 — Bảng so sánh Develop vs Production
| Feature | Develop (❌) | Production (✅) | Vì sao quan trọng? |
|---------|-------------|----------------|--------------------|
| Config | Hardcode trong code | Đọc từ env vars | _[điền]_ |
| Secrets | `api_key = "sk-abc123"` | `os.getenv("OPENAI_API_KEY")` | _[điền]_ |
| Port | Cố định `8000` | Từ biến `PORT` | _[điền]_ |
| Health check | Không có | `GET /health` | _[điền]_ |
| Shutdown | Tắt đột ngột | Graceful — hoàn thành request hiện tại | _[điền]_ |
| Logging | `print()` | Structured JSON logging | _[điền]_ |

### Câu hỏi thảo luận
1. Push code có API key hardcode lên GitHub public thì sao? → _[điền: secret bị lộ, nằm trong lịch sử git, phải rotate key ngay...]_
2. Vì sao stateless quan trọng khi scale? → _[điền]_
3. "dev/prod parity" (12-factor) nghĩa là gì trong thực tế? → _[điền]_

---

## Part 2 — Docker

### Exercise 2.1 — Đọc hiểu Dockerfile
1. Base image: _[điền]_
2. Working directory: _[điền]_
3. Vì sao `COPY requirements.txt` + `RUN pip install` đặt TRƯỚC `COPY . .`? → _[điền: tận dụng Docker layer cache, đổi source không phải cài lại deps]_
4. `CMD` vs `ENTRYPOINT`: _[điền]_

### Exercise 2.3 — So sánh image size (single vs multi-stage)
- Single-stage (`python:3.11` base): _[X]_ MB
- Multi-stage (`python:3.11-slim`): _[Y]_ MB
- Giảm: _[Z]_ %
- Lý do giảm: _[điền: final image không chứa pip / build tools]_

### Câu hỏi thảo luận
1. Vì sao copy `requirements.txt` trước rồi mới `COPY . .`? → _[điền]_
2. `.dockerignore` nên chứa gì? Vì sao loại `venv/` và `.env`? → _[điền]_
3. Agent cần đọc file từ disk thì mount volume thế nào? → _[điền: `-v host:container` / `volumes:` trong compose]_

---

## Part 3 — Cloud Deployment

### Exercise 3.1 — Deploy
- Platform: _[Railway / Render]_
- URL public: _[https://...]_  (chi tiết + lệnh test ở `DEPLOYMENT.md`)
- Screenshot: `screenshots/dashboard.png`, `screenshots/running.png`, `screenshots/test.png`

### Câu hỏi thảo luận
1. Vì sao serverless (Lambda) không phải lúc nào cũng tốt cho AI agent? → _[điền: cold start, timeout, giới hạn thời gian chạy...]_
2. "Cold start" là gì? Ảnh hưởng UX ra sao? → _[điền]_
3. Khi nào nên nâng từ Railway lên Cloud Run? → _[điền]_

---

## Part 4 — API Gateway & Security

### Exercise 4.1–4.3 — Kết quả test
Dán output test (API key đúng → 200, thiếu key → 401, spam → 429):
```text
[dán output curl / test ở đây]
```

### Exercise 4.4 — Cost guard
Giải thích cách làm cost guard của bạn (trong `06-lab-complete/app/cost_guard.py`):
- Tính cost theo token: `cost = input_tokens × giá_input + output_tokens × giá_output`
- Cộng dồn vào Redis theo ngày (`cost:YYYYMMDD`, `INCRBYFLOAT`)
- Trước mỗi call LLM gọi `check_budget()`; tổng ≥ `DAILY_BUDGET_USD` → trả **HTTP 402**
- _[bổ sung nhận xét của bạn]_

### Luồng bảo vệ (thứ tự)
`Auth (401) → Rate limit (429) → Validation (422) → Cost (402) → Agent (200)`

### Câu hỏi thảo luận
1. Khi nào dùng API Key vs JWT vs OAuth2? → _[điền]_
2. Rate limit bao nhiêu req/phút cho AI agent là hợp lý? → _[điền]_
3. API key bị lộ thì phát hiện và xử lý thế nào? → _[điền: rotate key, xem log bất thường...]_

---

## Part 5 — Scaling & Reliability

### Exercise 5.1–5.5 — Ghi chú & kết quả test
- `GET /health` (liveness) vs `GET /ready` (readiness): _[điền khác biệt + platform dùng để làm gì]_
- Graceful shutdown: SIGTERM → ngừng nhận request mới → chờ in-flight xong → exit 0. Kết quả test: _[điền]_
- Stateless + Redis: vì sao scale ngang cần bỏ state khỏi memory? → _[điền]_
- Test stateless (cùng session qua nhiều instance): _[dán output]_
- Load balancer Nginx round-robin: _[điền vai trò]_

---

## Output `check_production_ready.py` (PASS 12/12)

Dán nguyên phần "📋 Checklist Deliverable" sau khi chạy đầy đủ trên máy có Docker:

```text
[dán output: python check_production_ready.py  →  🎉 PASS 12/12]
```

---

## AI log

| # | Dùng AI gì | Hỏi gì | Nhận gì | Mình đã tự kiểm tra / sửa thế nào |
|---|-----------|--------|---------|-----------------------------------|
| 1 | Claude (Opus 4.8) | Nhờ hoàn thiện khung code Part 6 (`app/*.py`, Dockerfile, compose, .dockerignore, .env.example, railway.toml) theo hợp đồng trong README | Code 11 file đã điền hết TODO | Tự chạy `python check_production_ready.py` trên máy có Docker → xác nhận PASS 12/12; đọc lại từng file để giải thích được cho Lab Coach |
| 2 | _[điền nếu dùng tiếp]_ | | | |

> _Nhắc: Lab Coach có thể yêu cầu giải thích bất kỳ đoạn code nào trong `06-lab-complete/app/`. Hãy đọc kỹ phần giải thích code trước khi nộp._
