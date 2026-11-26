# Benchmark & Observability Report — Day 14

> Mọi con số phải lấy từ report JSON / CSV / screenshot thật, không ước lượng.

**Họ tên:** Bùi Xuân Thành (MSSV 2A202603521)
**Ngày chạy:** 2026-11-26 (mục 2 và 3)
**Môi trường (mục 2, 3):** Linux VM (Python 3.10.12) trên máy Windows `thanhpc`, 2 vCPU / 3.8 GB RAM. Agent develop chạy 1 process (`python app.py`), load generator chạy trên cùng máy. Mỗi lần đo 300 request. Mục 4 và 5 chạy bằng Docker Compose trên Windows + Docker Desktop.

---

## 1. SLO của agent

| SLI | SLO | Lý do chọn ngưỡng này |
|---|---|---|
| p95 latency `/ask` | < 500 ms | Mock LLM base ~120ms + jitter; đặt p95 < 500ms để 95% request vẫn nhanh dưới nửa giây, user không thấy chậm. (Điều chỉnh sau khi xem p95 thật ở mục 2.) |
| Error rate `/ask` | ≤ 2 % | Mock LLM cố ý lỗi upstream ~1% (`MOCK_ERROR_RATE=0.01`); đo thật dao động 0–1,33%. Ngưỡng 2% chừa biên cho dao động ngẫu nhiên nhưng vẫn bắt được sự cố thật (vd thí nghiệm A với 20% lỗi). Trùng với mặc định `--slo-error-rate` của `load_test.py`. |
| Accuracy trên golden dataset | ≥ 100 % | Golden dataset nhỏ (23 câu), agent v2 sau khi sửa KB đạt 100%; quality gate đặt `--min-accuracy 1.0` để chặn mọi regression trước khi deploy. |

---

## 2. Benchmark hiệu năng (develop, `load_test.py`)

### 2.1 Concurrency vs latency (agent v2)

| Concurrency | RPS | p50 (ms) | p95 (ms) | p99 (ms) | Error rate | SLO |
|---|---|---|---|---|---|---|
| 1 | 4.53 | 192.2 | 220.0 | 1672.0 | 1.33% | ✅ PASS |
| 10 | 34.46 | 186.9 | 221.1 | 1694.9 | 0.33% | ✅ PASS |
| 50 | 117.91 | 193.2 | 240.5 | 1717.9 | 0.67% | ✅ PASS |
| 100 | 58.99 | 403.4 | 3895.2 | 4162.7 | 0.00% | ❌ FAIL (p95) |

Nguồn: `reports/load_v2_c1.json`, `load_v2_c10.json`, `load_v2_c50.json`, `load_v2_c100.json` (300 request mỗi lần, `MOCK_SLOW_RATE` mặc định 0,03).

**Nhận xét:** RPS **không** tăng tuyến tính. Từ c=1 lên c=10, RPS tăng khoảng 7,6 lần (4,5 → 34,5); từ c=10 lên c=50 chỉ tăng thêm khoảng 3,4 lần (→ 117,9); đến c=100 thì RPS **giảm** còn 59 và p95 vọt lên 3,9 s.

- Ở concurrency thấp, mỗi request mất ~190 ms chủ yếu để **chờ** (mock LLM `await asyncio.sleep`), nên chạy song song gần như nhân thẳng throughput. Theo định luật Little, RPS ≈ concurrency / latency: c=10 → 10 / 0,258 s ≈ 39 req/s, sát với 34,5 đo được.
- Ở c=50, công thức dự đoán ~214 req/s nhưng chỉ đo được 118 req/s: hệ thống đã gần chạm trần. Nút thắt là **1 process uvicorn** (1 event loop) và **2 vCPU** dùng chung với chính công cụ load test.
- Ở c=100, request phải xếp hàng chờ CPU/event loop, nên p50 tăng gấp đôi (193 → 403 ms) và p95 vượt SLO gần 8 lần. Throughput giảm vì phần lớn thời gian là chờ trong hàng đợi chứ không phải xử lý.
- p99 ở mọi mức đều khoảng 1,7 s dù p95 vẫn đạt: đó là ~3% request "slow" của mock LLM.

Kết luận: với cấu hình này, điểm vận hành an toàn là khoảng c ≤ 50. Muốn phục vụ nhiều hơn phải scale ngang (thêm worker/instance, xem mục 5) chứ không thể chỉ tăng concurrency.

### 2.2 Tail latency

| `MOCK_SLOW_RATE` | avg (ms) | p95 (ms) | p99 (ms) |
|---|---|---|---|
| 0 | 189.7 | 217.5 | 225.0 |
| 0.03 (mặc định) | 249.5 | 228.0 | 1707.5 |
| 0.1 | 350.6 | 1686.2 | 1708.1 |

Nguồn: `reports/load_v2_slow_0.json`, `load_v2_slow_0.03.json`, `load_v2_slow_0.1.json` (300 request, concurrency 20). p50 gần như không đổi ở cả 3 mức (190,9 / 189,7 / 194,1 ms).

**Nhận xét:**
- **p99 nhạy nhất**: chỉ cần 3% request chậm là p99 nhảy từ 225 ms lên 1707 ms (gấp ~7,6 lần), trong khi p95 gần như không đổi (217 → 228 ms).
- **p95** chỉ "vỡ" khi tỉ lệ request chậm vượt 5%: ở 0,1 thì p95 = 1686 ms, vi phạm SLO 500 ms.
- **avg** đổi chậm và đánh lừa: ở 0,1, avg = 351 ms vẫn trông "dưới 500 ms, ổn", nhưng thực tế cứ 10 người thì 1 người phải chờ ~1,7 s.
- Throughput cũng giảm (102,5 → 68,8 → 48,2 req/s) vì request chậm chiếm giữ slot concurrency lâu.

Vì vậy SLO không nên đặt theo average: average bị số đông request nhanh kéo xuống nên che mất phần đuôi, mà phần đuôi lại là trải nghiệm thật của một nhóm người dùng. Đặt SLO theo percentile (p95/p99) mới phản ánh đúng "bao nhiêu % người dùng bị chậm".

---

## 3. Benchmark chất lượng (develop, `eval/run_eval.py`)

| Chỉ số | Agent v1 | Agent v2 | Agent v2 (sau khi sửa KB) |
|---|---|---|---|
| Accuracy | 4.3% (1/23) | 91.3% (21/23) | 100.0% (23/23) |
| Avg tokens / câu | 56.5 | 109.0 | 118.2 |
| Tổng cost (USD) | 0.000396 | 0.000760 | 0.000825 |
| Cost / câu đúng (USD) | 0.00039555 | 0.00003619 | 0.00003589 |
| Quality gate | ❌ FAIL (gate 80%) | ✅ PASS (gate 80%, baseline v1) | ✅ PASS (gate 100%, baseline v2) |

Nguồn: `reports/eval_v1.json`, `eval_v2.json` (`--baseline eval_v1.json`), `eval_v2_fixed.json` (`--baseline eval_v2.json --min-accuracy 1.0`). `eval_v2.json` chạy với `KNOWLEDGE_BASE` gốc (lấy lại từ git, commit `83e677f`); `eval_v2_fixed.json` chạy với KB đã sửa.

**Những câu v2 trả lời sai ban đầu và cách bạn sửa:** v2 ban đầu đạt 21/23. Sau khi sửa KB: 23/23, **2 câu được cải thiện, 0 regression**.

| ID | Keyword bị thiếu | Bạn đã sửa gì |
|---|---|---|
| security-02 | "token", "hết hạn", "chữ ký" (score 0.00, không có tài liệu nào khớp) | Thêm entry KB về *JWT* (trigger `jwt`), doc mô tả JWT là token có chữ ký số và thời hạn hết hạn |
| scaling-03 | "cpu", "memory", "custom metrics" (score 0.00) | Thêm entry KB về *Kubernetes HPA* (trigger `hpa`/`kubernetes`), doc chứa CPU, memory, custom metrics |

> Ngoài ra có thêm 1 entry về *deploy* (`basic-01`) để câu này được trả lời bằng tài liệu thay vì câu trả lời dự phòng; câu này vốn đã đúng nên không tính là sửa lỗi. Keyword kích hoạt được chọn riêng cho từng câu để không làm thay đổi tài liệu retrieve của các câu khác, nên không có regression. Không chỉnh `golden_dataset.jsonl`.

**Nhận xét về trade-off chất lượng / chi phí / latency giữa v1 và v2:**
- **Chất lượng:** v2 có retrieval nên accuracy tăng từ 4,3% lên 91,3% (sau sửa KB: 100%).
- **Chi phí:** v2 tốn gấp ~1,9 lần token mỗi câu (56,5 → 109) vì nhét tài liệu vào prompt, nên tổng cost tăng 0,000396 → 0,000760 USD. Nhưng **cost trên mỗi câu đúng rẻ hơn ~11 lần** (0,000396 → 0,0000362 USD). Đây mới là chỉ số nên so sánh, vì một câu trả lời rẻ mà sai thì vô giá trị. Sửa KB tốn thêm ~9 token/câu (+8%) nhưng cost/câu đúng còn giảm nhẹ.
- **Latency:** v2 thêm bước retrieval (~20 ms) và prompt dài hơn. p95 của lần eval tăng 187 → 1502 ms chủ yếu do 2 request rơi vào nhóm "slow" của mock trong mẫu nhỏ 23 câu (p50 chỉ tăng 160 → 194 ms). Với mẫu nhỏ, p95 của eval rất nhiễu, nên đánh giá latency phải dựa vào load test ở mục 2.

**Quality gate (bài tập 4):** chạy eval cho v1 với `--baseline reports/eval_v2.json` → **exit code 1**: accuracy 4,3% < 80% và **20 câu bị regression**. Bước GitHub Actions chặn merge:

```yaml
- name: Quality gate (eval)
  run: |
    python eval/run_eval.py --url http://localhost:8000 \
      --baseline reports/eval_v2_fixed.json --min-accuracy 1.0
  # exit code != 0 (accuracy dưới ngưỡng hoặc có regression) → job fail → PR không merge được
```

---

## 4. Observability stack (production)

### 4.1 Screenshot

- [ ] Dashboard Grafana khi đang có tải (thấy rõ Golden Signals)
- [ ] Một trace chậm trong Jaeger (thấy span nào chiếm thời gian)
- [ ] Một trace lỗi trong Jaeger (có event `exception`)
- [ ] Trang Alerts của Prometheus với ít nhất 1 alert đang **firing**

### 4.2 Thí nghiệm "phá hệ thống"

| # | Thay đổi | Alert nào firing | Thời gian từ lúc đổi → firing | Panel nào phản ánh rõ nhất |
|---|---|---|---|---|
| A | `MOCK_ERROR_RATE=0.2` | | | |
| B | `MOCK_SLOW_RATE=0.3` | | | |
| C | `LLM_MODEL=mock-llm-large` | | | |
| D | `docker pause` 1 instance | | | |
| E | `AGENT_VERSION=v1` | | | |

**Thí nghiệm E không làm alert nào firing. Bạn sẽ phát hiện loại sự cố này trong production bằng cách nào?**

...

### 4.3 Debug bằng trace

Chọn 1 trace chậm nhất bạn tìm được:

- `trace_id`: ...
- Tổng thời gian: ... ms
- Span chiếm nhiều thời gian nhất: ... (... ms, ...%)
- Dòng log tương ứng (grep theo `trace_id`):

```json

```

---

## 5. Benchmark scaling (production, Locust headless, 100 users, 2 phút)

| Số instance | RPS | p50 (ms) | p95 (ms) | p99 (ms) | Failures |
|---|---|---|---|---|---|
| 1 | | | | | |
| 3 | | | | | |

**Giải thích kết quả:** Scale có cải thiện p95 không? Nút thắt nằm ở đâu?

...

---

## 6. Kết luận

- 3 điều bạn học được về benchmark & observability:
  1. ...
  2. ...
  3. ...
- Nếu đưa agent này lên production thật, bạn sẽ thêm metric / alert nào nữa?

...
