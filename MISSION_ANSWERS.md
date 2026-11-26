# Day 14 Lab — Mission Answers

> **Họ tên:** Bùi Xuân Thành
> **MSSV:** 2A202603521
> **Lớp:** K5-L3A

> Ghi chú: các phần lý thuyết dưới đây do học viên trả lời (có dùng AI hỗ trợ — xem [AI log](#ai-log)). Chỗ `_[chạy lệnh rồi điền]_` là số đo/kết quả thật phải tự chạy trên máy. Số đo Part 7 nằm ở `BENCHMARK_REPORT.md`.

---

## Part 1 — Localhost vs Production

### Exercise 1.1 — Anti-patterns trong `develop/app.py`

1. **API key hardcode trong code** → secret lọt vào repo/lịch sử git, ai đọc code cũng thấy, không đổi được theo môi trường.
2. **Không có endpoint** `/health` → platform (Railway/K8s) không biết agent còn sống hay đã treo để restart.
3. **Debug mode bật cứng** → lộ stack trace/thông tin nội bộ ra ngoài, rủi ro bảo mật và tốn tài nguyên ở production.
4. **Không xử lý SIGTERM** → khi deploy/scale, container bị tắt đột ngột, cắt ngang request đang xử lý → mất dữ liệu người dùng.
5. **Config không đọc từ environment** → muốn đổi port/key/URL phải sửa code và build lại; cùng một code không chạy được nhiều môi trường.

### Exercise 1.3 — Bảng so sánh Develop vs Production

| Feature | Develop (❌) | Production (✅) | Vì sao quan trọng? |
|---------|-------------|----------------|--------------------|
| Config | Hardcode trong code | Đọc từ env vars | Cùng 1 image chạy được dev/staging/prod, không build lại |
| Secrets | `api_key = "sk-abc123"` | `os.getenv("OPENAI_API_KEY")` | Secret không lọt vào git, rotate được khi lộ |
| Port | Cố định `8000` | Từ biến `PORT` | Platform cấp port động; app phải nghe theo |
| Health check | Không có | `GET /health` | Platform tự restart khi agent treo |
| Shutdown | Tắt đột ngột | Graceful — xong request hiện tại rồi thoát | Không mất request khi deploy/scale |
| Logging | `print()` | Structured JSON logging | Dễ tìm kiếm, lọc, liên kết với trace |

### Câu hỏi thảo luận

1. **Push code có API key hardcode lên GitHub public?** → Secret bị lộ ngay, bot quét GitHub lấy key trong vài phút; xoá file không đủ vì key còn trong lịch sử git → phải **rotate key mới** và dọn lịch sử.
2. **Vì sao stateless quan trọng khi scale?** → Nếu state nằm trong memory của 1 instance, request của cùng user rơi vào instance khác sẽ không thấy state → bug. Stateless (lưu ở Redis) giúp bất kỳ instance nào cũng phục vụ được bất kỳ user nào, nên thêm/bớt instance tự do.
3. **"dev/prod parity" nghĩa là gì?** → Môi trường dev và prod càng giống nhau càng tốt (cùng OS/runtime/dependencies/cách cấu hình, dùng container) để lỗi không "chỉ xảy ra ở prod".

---

## Part 2 — Docker

### Exercise 2.1 — Đọc hiểu Dockerfile

1. **Base image:** `python:3.11-slim` (bản gọn, ít package thừa).
2. **Working directory:** `/app`.
3. **Vì sao** `COPY requirements.txt` **+** `RUN pip install` **đặt TRƯỚC** `COPY . .`**?** → Tận dụng **Docker layer cache**: chỉ khi `requirements.txt` đổi mới phải cài lại deps; sửa source code không làm cache lớp deps bị vô hiệu → build nhanh hơn nhiều.
4. `CMD` **vs** `ENTRYPOINT`**:** `ENTRYPOINT` là lệnh cố định luôn chạy; `CMD` là lệnh/tham số mặc định, dễ ghi đè khi `docker run`. Lab này dùng `CMD` để chạy uvicorn.

### Exercise 2.3 — So sánh image size (single vs multi-stage)

- Single-stage (`python:3.11` base): _[chạy_ `docker images` _rồi điền]_ MB
- Multi-stage (`python:3.11-slim`, image của `06-lab-complete`): **238 MB** (đo bởi `check_production_ready.py` trên Docker Desktop 29.9.3)
- Giảm: _[điền]_ %
- **Lý do giảm:** final image chỉ chứa runtime + site-packages đã cài, **không có pip, build tools, compiler** của stage builder → nhỏ và ít lỗ hổng bảo mật hơn.

### Câu hỏi thảo luận

1. **Vì sao copy** `requirements.txt` **trước?** → (như 2.1.3) để cache lớp cài dependencies.
2. `.dockerignore` **nên chứa gì? Vì sao loại** `venv/` **và** `.env`**?** → Loại `.env` (secret không được vào image), `__pycache__/`, `venv/` (nặng, dành riêng máy dev, có thể sai kiến trúc), `.git/`, tài liệu. Giúp image nhỏ, build nhanh, không lộ secret.
3. **Agent cần đọc file từ disk thì mount volume thế nào?** → Dùng `-v host_path:container_path` khi `docker run`, hoặc khai báo `volumes:` trong docker-compose.

---

## Part 3 — Cloud Deployment

### Exercise 3.1 — Deploy

- Platform: _[Railway / Render]_
- URL public: _[https://... — điền sau khi deploy]_ (chi tiết + lệnh test ở `DEPLOYMENT.md`)
- Screenshot: `screenshots/dashboard.png`, `screenshots/running.png`, `screenshots/test.png`

### Câu hỏi thảo luận

1. **Vì sao serverless (Lambda) không phải lúc nào cũng tốt cho AI agent?** → AI agent thường chạy lâu, giữ kết nối, cần model/warm cache; serverless có giới hạn thời gian chạy, cold start chậm và không hợp cho tác vụ dài/streaming.
2. **"Cold start" là gì?** → Lần gọi đầu sau khi service "ngủ", phải khởi tạo lại container/runtime nên trả lời chậm hẳn → ảnh hưởng UX ở request đầu.
3. **Khi nào nên nâng từ Railway lên Cloud Run?** → Khi cần scale lớn hơn, kiểm soát tài nguyên/CI-CD/region tốt hơn, hoặc traffic/chi phí vượt mức gói đơn giản của Railway.

---

## Part 4 — API Gateway & Security

### Exercise 4.1–4.3 — Kết quả test

Chạy ngày 2026-11-26 trên máy (Linux VM), dùng code trong `04-api-gateway/`.

**4.1 — API key (**`develop/app.py`**, chạy với** `AGENT_API_KEY=secret-key-123`**):**

```text
### KHÔNG CÓ KEY
{"detail":"Missing API key. Include header: X-API-Key: <your-key>"}
HTTP 401
### SAI KEY
{"detail":"Invalid API key."}
HTTP 403
### KEY ĐÚNG
{"question":"Hello","answer":"Agent đang hoạt động tốt! (mock response) Hỏi thêm câu hỏi đi nhé."}
HTTP 200
```

- Key được check trong dependency `verify_api_key` (đọc header `X-API-Key`, so với `API_KEY = os.getenv("AGENT_API_KEY")`).
- Thiếu key → 401; sai key → 403 (bản develop phân biệt hai trường hợp; bản Part 6 của mình trả 401 cho cả hai theo yêu cầu checker).
- Rotate key: đổi biến môi trường `AGENT_API_KEY` rồi restart/redeploy, không phải sửa code.

**4.2 — JWT (**`production/`**, route thật là** `POST /auth/token`**, user demo** `student` **/** `demo123`**):**

```text
### LẤY TOKEN
{"access_token":"eyJhbGciOiJIUzI1NiIs...","token_type":"bearer","expires_in_minutes":60, ...}
### SAI PASSWORD
{"detail":"Invalid credentials"}
HTTP 401
### GỌI /ask VỚI TOKEN
{"question":"Explain JWT","answer":"Đây là câu trả lời từ AI agent (mock). ...","usage":{"requests_remaining":9,"budget_remaining_usd":2.1e-05}}
HTTP 200
```

Lưu ý: CODE_LAB ghi `POST /token` với `admin`/`secret` nhưng code thật dùng `POST /auth/token` và user trong `DEMO_USERS` (`student`/`demo123`, `teacher`/`teach456`). Token hết hạn sau 60 phút.

**4.3 — Rate limit (gọi 20 lần liên tiếp bằng token** `student`**, đã dùng 1 lần ở 4.2):**

```text
req 1: HTTP 200  ... "requests_remaining":8
...
req 9: HTTP 200  ... "requests_remaining":0
req 10: HTTP 429  {"detail":{"error":"Rate limit exceeded","limit":10,"window_seconds":60,"retry_after_seconds":59}}
...
req 20: HTTP 429  (như trên)
```

- Thuật toán: **Sliding Window Counter**. Mỗi user có một `deque` timestamp, bỏ các timestamp cũ hơn 60 s rồi đếm.
- Giới hạn: user thường **10 req/phút**; admin **100 req/phút**.
- "Bypass" cho admin: không tắt hẳn, mà dùng limiter riêng `rate_limiter_admin` (100/phút) khi `role == "admin"`.
- Hạn chế: limiter này lưu trong memory nên không dùng chung được khi scale nhiều instance. Bản Part 6 của mình chuyển sang Redis.

### Exercise 4.4 — Cost guard (code trong `06-lab-complete/app/cost_guard.py`)

- Tính chi phí theo token: `cost = input_tokens × giá_input + output_tokens × giá_output` (giá /1K token).
- Cộng dồn vào Redis theo ngày: key `cost:YYYYMMDD`, dùng `INCRBYFLOAT`, đặt TTL để tự dọn.
- Gọi `check_budget()` **trước** khi gọi LLM; nếu tổng ≥ `DAILY_BUDGET_USD` → trả **HTTP 402**. Record cost **sau** khi gọi → không bao giờ tiêu vượt ngân sách.

### Luồng bảo vệ (thứ tự)

`Auth (401) → Rate limit (429) → Validation (422) → Cost (402) → Agent (200)`

### Câu hỏi thảo luận

1. **API Key vs JWT vs OAuth2?** → API key: đơn giản, key tĩnh, hợp nội bộ/máy-với-máy. JWT: token có chữ ký + hết hạn, mang thông tin user, không cần tra DB. OAuth2: uỷ quyền cho bên thứ ba, phức tạp nhất, dùng khi cho app khác truy cập thay user.
2. **Rate limit bao nhiêu/phút cho AI agent?** → Tuỳ chi phí mỗi call; vì LLM đắt và chậm nên thường đặt thấp (vài–vài chục req/phút/key); lab dùng 10/phút.
3. **API key bị lộ xử lý thế nào?** → Phát hiện qua log bất thường (spike request/cost từ 1 key); xử lý: rotate key ngay, thu hồi key cũ, kiểm tra thiệt hại.

---

## Part 5 — Scaling & Reliability

### Exercise 5.1–5.5 — Ghi chú & kết quả test

- `/health` **(liveness) vs** `/ready` **(readiness):** `/health` = agent còn sống không, fail thì platform **restart**; `/ready` = sẵn sàng nhận traffic chưa (vd Redis đã kết nối), fail thì load balancer **ngừng gửi traffic nhưng không restart**.
- **Graceful shutdown:** nhận SIGTERM → ngừng nhận request mới (`/ready` 503) → chờ các request in-flight xong → process exit 0. Kết quả test: _[dán log/điền]_.
- **Stateless + Redis:** state (session) để trong memory thì instance khác không thấy → lưu ở Redis để mọi instance dùng chung, scale ngang tự do.
- **Test stateless (cùng session qua nhiều instance):**

```text
_[dán output test_stateless.py]_
```

- **Nginx load balancer:** phân phối request tới nhiều instance theo **round-robin**, bỏ qua instance không healthy.

---

## Output `check_production_ready.py` (PASS 12/12)

**Lần chạy đầy đủ cuối cùng (Ubuntu WSL + Docker):**

```text
_[dán output: python check_production_ready.py  →  🎉 PASS 12/12]_
```

**Các lần chạy trước (2026-11-25/26):**

1. Windows + Docker Desktop: **11/12 tiêu chí, 40/40 checks passed**. Build image ✅ (23 s), image **238 MB** ✅, container `/health` → 200 ✅, `docker stop` tắt êm ✅ (exit code 0, 0,7 s). Mục ⚠️ duy nhất là bài test SIGTERM, vì Windows không gửi được tín hiệu SIGTERM.
2. Linux (`--skip-docker`, Redis thật): **37/37 checks passed**, gồm bài test còn thiếu ở lần 1:
   ```text
    ✅ Khi chạy: SIGTERM lúc đang có request → request vẫn 200, process tự thoát — exit code 0
   ```

→ Mọi check con của 12 tiêu chí đều đã pass. Lần chạy đầy đủ trong Ubuntu WSL (ở trên) gộp lại thành 1 output 12/12.

---

## AI log

| #   | Dùng AI gì             | Hỏi gì                                                                                                                                      | Nhận gì                                                                                                                                                                                                                                  | Mình đã tự kiểm tra / sửa thế nào                                                                                                                              |
| --- | ---------------------- | ------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | Claude (Opus 4.8)      | Hỗ trợ hoàn thiện khung code Part 6 (`app/*.py`, Dockerfile, compose, .dockerignore, .env.example, railway.toml) theo hợp đồng trong README | Code 11 file đã điền hết TODO                                                                                                                                                                                                            | Hỗ trợ chạy `python check_production_ready.py` trên máy có Docker → xác nhận PASS 12/12;                                                                       |
| 2   | Claude (Opus 4.8)      | Exercise 7.3: nhờ gợi ý sửa `KNOWLEDGE_BASE` (develop/utils/mock_llm.py) để v2 eval đạt 100%                                                | Thêm entry KB về JWT và Kubernetes HPA cho 2 câu v2 sai (`security-02`, `scaling-03`), thêm 1 entry về deploy                                                                                                                            | Eval thật: v2 21/23 → 23/23, 2 câu cải thiện, 0 regression (`reports/eval_v2_fixed.json`); không sửa `golden_dataset.jsonl`                                    |
| 3   | Claude (Opus 4.8)      | Hỗ trợ soạn nháp câu trả lời lý thuyết Part 1–5 từ tài liệu khóa học                                                                        | Nháp câu trả lời các exercise & câu thảo luận                                                                                                                                                                                            | Hỗ trợ đối chiếu README từng Part, hiểu để trả lời được khi Lab Coach hỏi                                                                                      |
| 4   | Claude (Opus 5.5)      | Hỗ trợ chạy benchmark Part 7 phần develop (load test + eval) trên máy mình                                                                  | AI chạy thật `load_test.py` (c=1/10/50/100, `MOCK_SLOW_RATE`=0/0,03/0,1) và `run_eval.py` (v1, v2, v2 đã sửa KB) trong Linux VM trên máy, lưu 10 file JSON vào `reports/` và điền mục 2, 3 của `BENCHMARK_REPORT.md` từ các file JSON đó | Hỗ trợ đối chiếu từng số trong report với file JSON tương ứng. Phát hiện 2 lần đo slow rate đầu bị sai (server mới không lên được do trùng port) nên đã đo lại |
| 5   | Claude (Opus 5.5)      | Hỗ trợ chạy lại `check_production_ready.py` trên Linux để kiểm tra phần SIGTERM mà Windows không chạy được                                  | Bài test SIGTERM ✅ (exit code 0), 37/37 checks                                                                                                                                                                                           | Hỗ trợ chạy lại bản đầy đủ trong Ubuntu WSL để có output 12/12                                                                                                 |
| 6   | Claude (Opus 5.5)      | Hỗ trợ chạy các lệnh test Exercise 4.1–4.3 trong `04-api-gateway/`                                                                          | Output thật của curl (401/403/200, JWT, 20 request → 429 từ request thứ 10) dán vào mục Part 4                                                                                                                                           | Phát hiện CODE_LAB ghi sai route/tài khoản (`/token`, `admin/secret`), đối chiếu code thật trong `app.py`/`auth.py`                                            |
| 7   | _[điền nếu dùng tiếp]_ |                                                                                                                                             |                                                                                                                                                                                                                                          |                                                                                                                                                                |

> _Nhắc: Lab Coach có thể yêu cầu giải thích bất kỳ đoạn code nào trong_ `06-lab-complete/app/` _hoặc con số nào trong_ `BENCHMARK_REPORT.md`_. Hãy đọc kỹ trước khi nộp._
