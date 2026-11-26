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

- [x] Dashboard Grafana khi đang có tải (thấy rõ Golden Signals) → `screenshots/grafana-dashboard.png`
- [x] Một trace chậm trong Jaeger (thấy span nào chiếm thời gian) → `screenshots/jaeger-slow-trace.png`
- [x] Một trace lỗi trong Jaeger (có event `exception`) → `screenshots/jaeger-error-trace.png` (HTTP 503, span `chat mock-llm-small` có `error.type=upstream_unavailable`, event `exception`: `LLMError: Upstream LLM error: 503 Service Unavailable (mock)` kèm stacktrace)
- [x] Trang Alerts của Prometheus với ít nhất 1 alert đang **firing** → `screenshots/prometheus-alert-firing.png` (`AgentHighErrorRate`, value 0,2076)

Ảnh bổ sung: `prometheus-alert-cost-firing.png` (`LLMCostBurnRateHigh` firing ngay dưới tải bình thường, xem mục 4.2) và `grafana-experiments.png` (hàng LLM + Instances sau các thí nghiệm B, D, E).

### 4.2 Thí nghiệm "phá hệ thống"

| # | Thay đổi | Alert nào firing | Thời gian từ lúc đổi → firing | Panel nào phản ánh rõ nhất |
|---|---|---|---|---|
| A | `MOCK_ERROR_RATE=0.2` | `AgentHighErrorRate` (critical), value 0,2076 | **~2 phút** (đổi 00:28:30; lúc ~00:31 alert đã active 1m46s) | Error rate (Golden Signals) đỏ; Requests/s theo status thấy 503 tăng; Jaeger có trace lỗi |
| B | `MOCK_SLOW_RATE=0.3` | `AgentHighLatencyP95` (warning) | **~3 phút** (đổi 00:36:17 → pending ~00:37 → firing ~00:39) | LLM latency p95 theo model lên **1,92 s** (00:37–00:41); Latency p95/p99 tăng vọt trong khi p50 gần như đứng yên |
| C | `LLM_MODEL=mock-llm-large` | `LLMCostBurnRateHigh` (warning) | **~2–3 phút** (đổi 00:50:43 → firing lúc ~00:53) | Cost burn rate (USD/giờ) và LLM cost (1h) |
| D | `docker pause production-agent-1` | `AgentInstanceDown` (critical) | **< 1 phút** (pause 00:43:19 → firing trước 00:44) | Instances up 2 → 1; Requests/s theo instance: 1 instance về 0, instance còn lại gánh toàn bộ tải |
| E | `AGENT_VERSION=v1` | **Không có** | — | Bảng "Phiên bản đang chạy" đổi sang `v1`; Tokens/s giảm rõ (không còn tài liệu trong prompt); Cost burn rate giảm ~0,70 → ~0,50 USD/giờ |

Điều kiện chạy: Locust web UI giữ 10 user (ban đầu 30, xem ghi chú bên dưới), stack 2 instance, đổi cấu hình qua `.env` + `docker compose up -d`, mỗi thí nghiệm đợi alert về `inactive` rồi mới làm cái tiếp theo.

**Nhận xét thời gian:** thời gian từ lúc đổi đến lúc firing ≈ thời gian recreate container + thời gian cửa sổ `rate[...]` gom đủ dữ liệu xấu + `for:` của rule. Vì vậy D nhanh nhất (`up == 0`, `for: 30s`, scrape 5 s), còn B chậm nhất (`for: 2m`). Ngưỡng `for` là đánh đổi giữa phát hiện nhanh và tránh báo động giả do một vài request lẻ.

**Phát hiện thêm: ngưỡng alert chi phí bị đặt thấp so với tải.** Trước khi làm thí nghiệm nào, với 30 user Locust (~18,7 req/s), `LLMCostBurnRateHigh` **đã firing** (`screenshots/prometheus-alert-cost-firing.png`). Theo log mỗi request tốn ~0,000047 USD, tức ≈ 18,7 × 0,000047 × 3600 ≈ **3,2 USD/giờ**, vượt ngưỡng 2 USD/giờ dù hệ thống hoàn toàn bình thường. Phải giảm xuống 10 user (~1 USD/giờ) thì thí nghiệm C mới đo được. Bài học: ngưỡng chi phí tuyệt đối phụ thuộc lượng traffic. Nên alert theo **cost / request** (hoặc theo ngân sách ngày), hoặc đặt ngưỡng dựa trên traffic dự kiến.

**Thí nghiệm E không làm alert nào firing. Bạn sẽ phát hiện loại sự cố này trong production bằng cách nào?**

E là lỗi **chất lượng** chứ không phải lỗi **hạ tầng**: request vẫn 200, vẫn nhanh, thậm chí rẻ hơn, nên 4 alert hạ tầng đều xanh. Ở mục 3, chính v1 chỉ đúng 4,3% trên golden dataset. Cách phát hiện:
1. **Chặn trước khi deploy:** chạy `eval/run_eval.py --baseline ... --min-accuracy 1.0` trong CI (mục 3). Phiên bản tụt chất lượng hoặc có regression sẽ bị fail, không được merge/deploy.
2. **Metric chất lượng gián tiếp có alert:** panel retrieval hit ratio và tokens/s đều đổi rõ khi về v1. Nên thêm alert khi retrieval hit ratio hoặc input tokens/request giảm đột ngột so với baseline.
3. **Theo dõi phiên bản:** bảng "Phiên bản đang chạy" và deploy marker giúp nối thời điểm đổi version với thay đổi chất lượng.
4. **Đánh giá online:** lấy mẫu một phần nhỏ traffic thật để chấm tự động (keyword/LLM-as-judge), kết hợp phản hồi người dùng (👍/👎). Tỉ lệ đánh giá xấu tăng thì báo động.

### 4.3 Debug bằng trace

Chọn 1 trace chậm nhất bạn tìm được:

- `trace_id`: `db18c83e45404f7b6f0100696086e7e2` (ảnh: `screenshots/jaeger-slow-trace.png`)
- Tổng thời gian: **1705,3 ms** (Jaeger hiển thị 1,7 s; 4 span, depth 3)
- Cây span:
  ```
  POST /ask                         ~1,7 s   (status 200)
  └── agent.run                     ~1,7 s
      ├── agent.retrieve_context     17,9 ms
      └── chat mock-llm-small       1683,5 ms   ← bắt đầu tại 20,9 ms
          model = mock-llm-small, input_tokens = 95, output_tokens = 55
  ```
- Span chiếm nhiều thời gian nhất: **`chat mock-llm-small` (1683,5 ms, 98,7%)**. Đây là một request rơi vào nhóm "slow" của mock LLM (`MOCK_SLOW_RATE`); phần code của agent (retrieval) chỉ mất ~18 ms. Muốn giảm tail latency phải xử lý ở phía LLM (timeout, retry/hedging, cache), tối ưu code agent không giúp được.
- Dòng log tương ứng (`docker compose logs agent | grep db18c83e...`):

```json
{"ts": "2026-11-26T08:17:03.706780+00:00", "level": "INFO", "service": "observable-agent", "instance": "9f9b0140aaca", "event": "llm_call", "trace_id": "db18c83e45404f7b6f0100696086e7e2", "span_id": "07c01b04c9523524", "request_id": "26dee3317562", "model": "mock-llm-small", "agent_version": "v2", "input_tokens": 95, "output_tokens": 55, "cost_usd": 4.7e-05, "llm_ms": 1683.5}
{"ts": "2026-11-26T08:17:03.707939+00:00", "level": "INFO", "service": "observable-agent", "instance": "9f9b0140aaca", "event": "http_request", "trace_id": "db18c83e45404f7b6f0100696086e7e2", "span_id": "07c01b04c9523524", "request_id": "26dee3317562", "method": "POST", "route": "/ask", "status": 200, "ms": 1705.3}
```

Nhờ `trace_id` có trong mọi dòng log nên đi được hai chiều: thấy request chậm trên dashboard → tìm trace trong Jaeger → grep log theo `trace_id` để biết instance (`9f9b0140aaca`), số token và chi phí của chính request đó.

---

## 5. Benchmark scaling (production, Locust headless, 100 users, 2 phút)

| Số instance | RPS | p50 (ms) | p95 (ms) | p99 (ms) | Failures |
|---|---|---|---|---|---|
| 1 | 60.31 | 190 | 220 | 1700 | 75 / 7207 (1.04%) |
| 3 | 60.08 | 190 | 220 | 1700 | 85 / 7177 (1.18%) |

Nguồn: `benchmark-results/scale_1_stats.csv`, `scale_3_stats.csv` (dòng `POST /ask`; Locust headless `-u 100 -r 10 -t 2m`, chạy 2026-11-26 trên Docker Desktop + WSL). Toàn bộ failures là `503 Service Unavailable`, tức lỗi upstream giả lập của mock LLM (`MOCK_ERROR_RATE=0.01`), không phải lỗi quá tải.

> Trước khi chạy được phải sửa 1 lỗi có sẵn trong `production/Dockerfile`: user `agent` có `HOME=/app` nên Python không tìm thấy thư viện cài ở `/home/agent/.local` → container crash liên tục (`ModuleNotFoundError: No module named 'uvicorn'`, Nginx trả 502). Sửa bằng `ENV PYTHONUSERBASE=/home/agent/.local`.

**Giải thích kết quả:** Scale từ 1 lên 3 instance **không cải thiện** RPS hay p95: hai lần chạy gần như trùng nhau (60 req/s, p50 190 ms, p95 220 ms, p99 1,7 s).

- **Tải bị giới hạn bởi phía client chứ không phải server.** Mỗi user Locust nghỉ 0,5–2 s (trung bình 1,25 s) giữa hai request (`wait_time = between(0.5, 2)`). Theo định luật Little, 100 user tạo tối đa khoảng 100 / (0,23 + 1,25) ≈ **68 req/s**, khớp với 66 req/s đo được (tính cả `/health`). Một instance đã phục vụ kịp lượng tải này nên thêm instance cũng không có thêm việc để làm.
- **Latency do mock LLM quyết định.** p50/p95 (190/220 ms) bằng đúng latency giả lập của LLM (120 ms + jitter 60 ms + retrieval ~20 ms). p99 ~1,7 s là ~3% request "slow" (`MOCK_SLOW_RATE=0.03`, mỗi request chậm thêm ~1,5 s). Thời gian này nằm trong lời gọi LLM, là dependency bên ngoài agent, nên scale agent không làm nó nhanh hơn (xem trace ở mục 4.3).
- Nút thắt vì vậy là **latency của LLM upstream**. Scale ngang chỉ có ích khi agent bị bão hoà CPU/hàng đợi (như mức c=100 ở mục 2.1, khi chỉ có 1 process). Để thấy lợi ích của scale cần tăng tải thật sự: nhiều user hơn, hoặc giảm `wait_time`. Còn để giảm p95/p99 thì phải xử lý phía LLM: timeout + retry/hedging, cache câu trả lời, dùng model nhanh hơn.

---

## 6. Kết luận

- 3 điều bạn học được về benchmark & observability:
  1. **Đo theo percentile, không theo trung bình.** Với 10% request chậm, avg chỉ 351 ms (trông vẫn ổn) nhưng p95 = 1686 ms. Phần đuôi mới là trải nghiệm thật của một nhóm người dùng (mục 2.2).
  2. **Phải biết nút thắt nằm ở đâu trước khi scale.** Scale 1 → 3 instance không cải thiện gì vì tải bị giới hạn ở phía client và latency do LLM upstream quyết định (98,7% thời gian của trace chậm nằm trong span LLM). Ngược lại, ở c=100 trên 1 process thì agent bão hoà thật (mục 2.1, 4.3, 5).
  3. **Metric hạ tầng không bắt được lỗi chất lượng.** Đổi về v1 làm accuracy rơi từ 100% xuống 4,3% nhưng không alert nào kêu. Cần eval + quality gate song song với giám sát hạ tầng. Một alert cũng cần hiệu chỉnh theo tải thật, như alert chi phí kêu ngay cả khi hệ thống bình thường.
- Nếu đưa agent này lên production thật, bạn sẽ thêm metric / alert nào nữa?
  - **Giám sát ở tầng load balancer + synthetic check từ bên ngoài:** lỗi 504 của Nginx khi một instance bị treo không xuất hiện trong metric của agent, vì request chưa tới được agent.
  - **Alert chất lượng:** retrieval hit ratio / input tokens per request giảm đột ngột, tỉ lệ phản hồi 👎 tăng, kết quả eval online định kỳ.
  - **Alert chi phí theo đơn vị:** cost/request hoặc % ngân sách ngày đã dùng, thay cho ngưỡng USD/giờ tuyệt đối.
  - **SLO burn-rate alert nhiều cửa sổ** (ví dụ 5 phút + 1 giờ) cho error rate và latency, để vừa bắt nhanh sự cố lớn vừa không báo giả.
  - **Saturation:** alert khi in-flight request hoặc hàng đợi tăng cao (dấu hiệu sắp bão hoà như ở c=100), và tỉ lệ lỗi/timeout của LLM theo từng provider/model.
