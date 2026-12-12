# Báo cáo cá nhân · Day26 Release gate — DoanDangKhoa-2A202603766

> Mọi số liệu dưới đây lấy từ report JSON, `release/audit_log.jsonl`, `release/registry.json` và trace Langfuse do chính lần chạy của tôi sinh ra. Giờ trong log là UTC; GMT+7 = UTC + 7 giờ.

## 1. Thông tin

- Họ tên: Doan Dang Khoa
- MSSV (trùng `student.yaml`): 2A202603766
- Email: <!-- TODO: điền email -->
- Link repository: https://github.com/ddkhoa2605/K5-Track2-DAY26-DoanDangKhoa-2A202603766-LLMOps-AgentOps-Release-Observability
- Dataset version (in ra khi chạy `eval`): `ds-a78ab13815` (20 ticket, 11 ticket cần tra cứu đơn). Dữ liệu cao điểm: `ds-3c6c7543e3`.
- Hệ điều hành / Python: Windows 11, Python 3.11.9 (venv `.venv`). Langfuse Cloud region US.

**CP0 — Cần hiểu.** Bộ ticket và lỗi hotfix được chọn theo MSSV nên mỗi học viên có số liệu, trace và lỗi riêng, khó sao chép bài. Mock LLM là deterministic (mỗi ticket có hạt giống cố định theo ticket id), nên coach chạy lại cùng MSSV sẽ ra đúng số liệu. Tôi đã kiểm tra: chạy lại `eval` bundle v1 trong process cho đúng metric như report đã nộp (score 0.816667).

## 2. CP1 — Trace agent ADK

| Ví dụ | Trace id | Ảnh |
|---|---|---|
| Example 1 (span tool `say_hello`) | `823c1c078bdd46b6c0b27ec8baea9819` | [cp1-trace-example1.png](../../submission/evidence/cp1-trace-example1.png) |
| Example 2 (tên/tag/metadata) | `2178ab212e2eb26edf0ce00a1ac3b17e` | [cp1-trace-named.png](../../submission/evidence/cp1-trace-named.png) |
| Example 3 (span từng agent) | `6837f1ad85847f67ef2029436e94d112` | [cp1-trace-pipeline.png](../../submission/evidence/cp1-trace-pipeline.png) |
| Example 4 (score) | `e1333ac7dfd6f60bb79108395df13b95` | [cp1-trace-score.png](../../submission/evidence/cp1-trace-score.png) |

- Example 1: cây span `invocation [hello_app] → agent_run [hello_agent] → call_llm, say_hello, call_llm`; output `Hello Langfuse 👋`.
- Example 2: tag `google-adk`, `cookbook`; metadata `example = named-trace`; user `2A202603766`.
- Example 3: `invoke_workflow research_pipeline` có hai span `agent_run [researcher]` (3.49s) và `agent_run [writer]` (4.63s); writer tóm tắt đúng nội dung researcher qua session state `research_findings`.
- Example 4: score `user-feedback` = 1.00 (NUMERIC), comment "The answer was helpful." gắn vào trace `adk-request`.
- **Vì sao Example 2 phải dùng `run_async()`:** `propagate_attributes(...)` đặt trace name/tag/metadata vào OTel context của đoạn code đang chạy. `runner.run()` là bản đồng bộ chạy generator ở luồng/event loop riêng, nên context này không đi theo sang nơi sinh span và attributes không vào span. `run_async()` chạy trong cùng task asyncio nên giữ được context; vì thế trace `2178ab21…` có đủ tên, tag và metadata (xem ảnh), còn Example 1 dùng `run()` không có tag.
- Gặp lỗi 429 ở lần chạy đầu, xem mục 8.

## 3. CP2 — Release unit và baseline

- **Digest của v1:** `sha256:417e8368e80dc27a` (đăng ký thành version 1, nhãn `production`).
- **Trường trong digest:** `model`, `params`, `prompt`, `tools`. **Không nằm trong digest:** `name`, `description`, `commit_message`. Lý do: chỉ bốn trường đầu quyết định hành vi của trợ lý; sửa mô tả hay commit message không đổi hành vi nên không được tạo ra một "bản phát hành" mới. Ngược lại đổi một tham số (ví dụ temperature 0.2 → 0.3) phải ra digest khác để rollback khôi phục đúng thứ đã chạy. Digest không phụ thuộc thứ tự key (tôi dùng JSON chuẩn hóa `sort_keys=True`).
- **Metric baseline v1** ([eval-v1-417e8368.json](../../submission/reports/eval-v1-417e8368.json)): n=20, judge_coverage 100%, **score 81.7%** (category 90.0%, priority 80.0%, **escalate 75.0%**), json_valid 95.0%, tool_error 0.0%, p95 1082 ms, cost/item $0.000064.
- **Field yếu nhất: `escalate` (75%).** Hai trace minh họa (mô hình báo `escalate: true` trong khi gold là `false`, escalate thừa):
  - T010 (đơn LX578985 trễ 2 ngày) — trace `8a69d4b4c8a641cfaf30882736fdc53f`, [ảnh](../../submission/evidence/cp2-trace-escalate-T010.png), output `escalate: true`.
  - T054 (đổi địa chỉ sang Đà Nẵng, đơn đi về địa chỉ cũ) — trace `37eff70f515d59cd2b7d2961f7b6c001`, [ảnh](../../submission/evidence/cp4-trace-v1.png), output `escalate: true`.
  - Thêm T008 (giao nhầm địa chỉ Hải Phòng) — trace `4ddfb9a2f9d2a036a915b5d3ed15418d`, [ảnh metadata](../../submission/evidence/cp2-trace-escalate-T008-metadata.png) ghi `version v1-417e8368`.
  - Ảnh lọc theo version: [cp2-langfuse-filter-v1.png](../../submission/evidence/cp2-langfuse-filter-v1.png) (`version:*v1-417e8368*`).
- **Sửa `v1.yaml` sau khi đăng ký:** tôi đổi temperature 0.2 → 0.3 rồi chạy `eval --label production`. CLI từ chối với lỗi *"File release/bundles/v1.yaml đã bị sửa sau khi đăng ký: digest sha256:f749318531a3be89 khác sha256:417e8368e80dc27a trong registry"* và thoát mã 1 ([log](../../submission/evidence/cp2-edit-v1-error.txt)); sau đó tôi hoàn tác bằng `git checkout`. Điều này đúng vì version phải bất biến: nếu v1 bị sửa tại chỗ thì nhãn `production` trỏ tới một thứ khác với thứ đã được eval và đăng ký, rollback về v1 sẽ không khôi phục hành vi cũ. Muốn đổi thì tạo bundle mới.

## 4. CP3 — Eval gate

- **Lần INCONCLUSIVE:** `eval --bundle release/bundles/v1.yaml --limit 10` rồi `gate` với baseline đầy đủ → **INCONCLUSIVE** (exit 2), lý do `candidate: n=10 < min_samples=15` ([log](../../submission/evidence/cp3-gate-inconclusive.txt)). Candidate lần này là chính v1 chạy 10 ticket (score 80.0%, escalate 70.0%).
- **Lần bundle `scratch/`:** `scratch/v1-temp.yaml` (v1 với temperature 0.9) → **FAIL** (exit 1). Score 68.3% (category 85%, priority 60%, escalate 60%); `score_drop` = **0.1333 > 0.02** hỏng, bốn check còn lại đạt (json_valid 0.95, tool_error 0.0, p95 ratio 1.0, cost ratio 1.0) ([log](../../submission/evidence/cp3-gate-scratch.txt)). Nhiệt độ cao làm giảm độ chính xác (priority, escalate) nhưng chưa làm hỏng JSON hay tăng chi phí, nên chỉ check so với baseline mới thấy.
- **INCONCLUSIVE khác FAIL:** FAIL nghĩa là đã đủ bằng chứng và bản mới kém hơn; INCONCLUSIVE nghĩa là chưa đủ bằng chứng để kết luận (n quá nhỏ hoặc judge chưa chấm đủ). Không được coi là PASS vì "không thấy lỗi" ≠ "đã chứng minh không lỗi": với n=10 một vài ticket sai là đủ làm lệch số liệu. Trong CP4, `--judge-timeout 0.3` làm coverage còn 80% < 90% nên gate trả INCONCLUSIVE và release bị `paused`.
- **Vì sao `score_drop` so với baseline:** hotfix ở CP5 có score 83.3%, vẫn cao hơn bất kỳ sàn tuyệt đối hợp lý nào (ví dụ 80%), nhưng thấp hơn baseline v2 (88.3%) đúng 5 điểm. Chỉ khi so với baseline đang chạy mới bắt được kiểu "tụt vài điểm nhưng vẫn trên ngưỡng".

## 5. CP4 — Candidate và phát hành

- **Sửa gì trong `v2.yaml`:** giữ `logix-mini`, temperature 0.2, max_tokens 256, tools; thêm vào prompt (1) luật `escalate` (true khi có khách VIP, hàng giá trị cao hoặc khiếu nại lặp lại), (2) định nghĩa P1/P2/P3, (3) một ví dụ. Nhắm vào `escalate` (field yếu nhất, 75%) và `priority` (80%).
- **Metric v1 → v2** (báo cáo gate lần promote `rel-efc76e4ef7`):

| Metric | v1 | v2 |
|---|---|---|
| score | 81.7% | **88.3%** |
| category / priority / escalate | 90% / 80% / 75% | 95% / 90% / **80%** |
| json_valid | 95.0% | 95.0% |
| p95 latency | 1082 ms | 1142 ms (ratio 1.0549, giới hạn 1.3) |
| cost / item | $0.000064 | $0.000086 (ratio 1.3438, giới hạn 2.0) |

  Gain của `escalate` chỉ 75% → 80% (tương ứng một ticket trên 20); phần tăng score chủ yếu đến từ priority (+10 điểm) và category (+5 điểm). Cỡ mẫu 20 nhỏ nên tôi không kết luận chắc về từng field.
- **Đánh đổi cost/latency:** prompt dài hơn nên chi phí tăng 34.4% và p95 tăng 5.5%, vẫn trong giới hạn policy (cost ≤ 2.0x, p95 ≤ 1.3x). `json_valid` của cả v1 và v2 đều đúng bằng ngưỡng 0.95 nên v2 chỉ qua nhờ dấu "bằng ngưỡng được tính là đạt", dư địa ở check này bằng 0.
- **Release `paused` và `promoted`:** `rel-099976ac5b` (judge-timeout 0.3, coverage 80% < 90%, INCONCLUSIVE → `paused`, production giữ v1) rồi `rel-efc76e4ef7` (PASS → `promoted`, production v2). Evidence: [paused](../../submission/evidence/cp4-release-paused.txt), [promoted](../../submission/evidence/cp4-release-promoted.txt), report `submission/reports/rel-099976ac5b-*.json` và `rel-efc76e4ef7-*.json`.
- **PR check xanh:** https://github.com/ddkhoa2605/K5-Track2-DAY26-DoanDangKhoa-2A202603766-LLMOps-AgentOps-Release-Observability/pull/1 (check `eval-gate` pass; [ảnh](../../submission/evidence/cp4-pr-green.png)). Đã merge vào `main`.
- **So sánh trace v1 và v2 trên cùng ticket T054:** v1 `37eff70f515d59cd2b7d2961f7b6c001` (version `v1-417e8368`, `escalate: true`, field_accuracy 0.67) và v2 `2999f1d4117a823c161d774cabca3721` (version `cand-5683f3ac`, `escalate: false`, field_accuracy 1.00). [Ảnh so sánh](../../submission/evidence/cp4-trace-v1-vs-v2.png), [metadata](../../submission/evidence/cp4-trace-v1-vs-v2-metadata.png). Lưu ý: ticket này ghi khách VIP nhưng gold `escalate=false`, nên tôi không giải thích việc v2 đúng ở đây bằng luật VIP; đây chỉ là một ticket đổi từ sai sang đúng.

## 6. CP5 — Báo cáo sự cố hotfix

- **Timeline** (UTC; GMT+7 = +7h):

| Giờ (UTC) | Sự kiện | Release id |
|---|---|---|
| 16:53 | PR #1 (v2) merge vào `main`, production = v2 | `rel-efc76e4ef7` |
| 16:54 | Mở PR #2 thêm `v3-hotfix.yaml` → check `eval-gate` **đỏ** (`score_drop` 0.0500 > 0.02) | — |
| 16:58:19 | `release` hotfix → **BLOCKED**, production giữ v2 | `rel-3608c7d339` |
| 16:58:31 | Sales ép: `release --override emergency-promotion-v1` (ticket INC-2612) → **OVERRIDE-PROMOTED**, production = v3 | `rel-9a7f0118fb` |
| 16:58:32 | `eval --label production` → thấy regression trên Langfuse (score 83.3%) | — |
| 16:58:45 | `rollback --to-version 2` (ticket INC-2613) → **ROLLED-BACK**, production = v2 | `rel-9a205fae2e` |

- **Thay đổi trong hotfix (`diff` với v2):** chỉ trường pinned `params`: `temperature` 0.2 → **1.0**, `max_tokens` giữ 256. Commit message của đồng nghiệp: "Câu trả lời tự nhiên, bớt máy móc cho đội CSKH" ([log diff](../../submission/evidence/cp5-diff-v2-v3.txt)). Digest v3 `sha256:717da3962e0512ce`.
- **Nguyên nhân gốc và chuỗi bằng chứng:** `temperature` 0.2 → 1.0 làm mô hình bớt chính xác ở cả ba field → biểu hiện trong trace (v3 có `version v3-717da396`, `temperature 1.0`; field_accuracy 0.67): T041 trace `d5b0aa68cc916bcccd904fcee10cf996` trả `priority: P3` (v2 đúng, trace `dad777b31647a17efdddd6a951cd99fa`); T054 trace `bb09c58c9056ce337b7e934d67530ab5` trả `escalate: true` (v2 đúng, trace `7698e2760deb3b2cddfe8bc699e652af`) → check gate hỏng: `score_drop` = **0.0500** so với ngưỡng 0.02 (score 88.3% → 83.3%; category 95→90, priority 90→85, escalate 80→75). Ảnh: [PR đỏ](../../submission/evidence/cp5-pr-red.png), [trace 1](../../submission/evidence/cp5-trace-hotfix-1.png) + [metadata](../../submission/evidence/cp5-trace-hotfix-1-metadata.png), [trace 2](../../submission/evidence/cp5-trace-hotfix-2.png) + [metadata](../../submission/evidence/cp5-trace-hotfix-2-metadata.png).
- **Nếu policy chỉ có ngưỡng tuyệt đối thì có bị bắt không?** **Không.** Hai check tuyệt đối đều đạt: `json_valid_rate` 0.95 ≥ 0.95 và `tool_error_rate` 0.0 ≤ 0.05; p95 ratio 0.9981 và cost ratio 1.0 cũng đạt. Chỉ check tương đối `score_drop` (0.0500 > 0.02) bắt được hotfix; bản v3 sẽ được promote nếu policy chỉ có ngưỡng tuyệt đối.
- **Override:** reason "Sales ép phát hành tối nay, chấp nhận rủi ro tạm thời", ticket `INC-2612`, tên override `emergency-promotion-v1` (nằm trong `allowed_overrides`). Nên kiểm soát: bắt buộc reason + ticket (code đã raise `ValueError` nếu thiếu, không ghi audit, không promote); chỉ người on-call/lead được dùng; cần người thứ hai duyệt; có thời hạn (tự rollback nếu không có đánh giá bổ sung trong X giờ); tự động chạy eval theo dõi ngay sau override và báo kênh sự cố; mọi override nằm trong audit log để rà soát sau.
- **Rollback:** lệnh `python src/run.py rollback --to-version 2 --reason "..." --ticket INC-2613`, mất **2.14 giây** (16:58:43 → 16:58:45), không chạy eval và không build/deploy ([log](../../submission/evidence/cp5-rollback-status.txt)). Nhanh hơn rollback code vì chỉ dời nhãn `production` sang một version đã được đăng ký với digest bất biến; không phải revert commit, build lại, chạy CI và deploy.
- **Phòng ngừa:** giữ check tương đối `score_drop` (đã chặn được hotfix); thêm check `temperature` thay đổi quá một mức cần review riêng; tăng cỡ mẫu (n=20 rất nhỏ); cấm đẩy override khi chưa có người thứ hai duyệt; bắt buộc PR cho mọi thay đổi bundle; theo dõi production sau mỗi lần promote.
- **Link PR có check `eval-gate` đỏ:** https://github.com/ddkhoa2605/K5-Track2-DAY26-DoanDangKhoa-2A202603766-LLMOps-AgentOps-Release-Observability/pull/2 (không merge).

## 7. Bonus

- **B1 — Canary:** tôi cài `StickyRouter.assign/abort` và viết [tests/test_my_canary.py](../../tests/test_my_canary.py) với 5 test: (1) cohort của các session đã gán không đổi khi tăng tỉ lệ 5 → 25 → 50; (2) test sẽ fail nếu `assign` bốc thăm lại mỗi lượt (session stable lúc 5% mà bucket < 50 phải vẫn stable khi lên 50%) — tôi đã kiểm chứng bằng một bản `assign` cố ý sai, 3 test fail; (3) session mới theo tỉ lệ hiện tại; (4) `abort` trả danh sách session canary đã sắp xếp, đưa `canary_percent` về 0, session mới đi stable, session cũ giữ cohort để drain; (5) `end_session` giải phóng assignment. **Vì sao hash ổn định theo session_id vẫn chưa đủ:** bucket của một session không đổi, nhưng ngưỡng so sánh `bucket < canary_percent` đổi khi tăng tỉ lệ; nếu mỗi lượt lại đánh giá theo tỉ lệ hiện tại thì session có bucket nằm giữa tỉ lệ cũ và mới đổi từ stable sang canary giữa hội thoại. Phải lưu cohort ở lần gán đầu.
- **B2 — Drift:** `python src/run.py drift` cho **PSI = 0.8941 → mức `drift`** ([log](../../submission/evidence/b2-drift.txt)): `giao_tre` tăng từ 20.0% lên 57.5%, `hang_hong` giảm 25% → 5%, `sai_dia_chi` 35% → 17.5%. Chạy `eval --label production --dataset peak` (v1, dataset `ds-3c6c7543e3`): score **78.3%** (so với 81.7% trên dữ liệu thường), category 80% (so với 90%), priority 80%, escalate 75%, json_valid 100% ([report](../../submission/reports/eval-v1-peak.json)). Vậy **metric production đổi dù bundle không đổi** vì đầu vào đổi. Ngưỡng cảnh báo đề xuất: PSI < 0.1 ổn định, ≥ 0.1 theo dõi, > 0.2 báo động; chỉ gửi cảnh báo khi PSI vượt ngưỡng ở ít nhất 2 cửa sổ liên tiếp và mỗi cửa sổ có ≥ 100–200 ticket (n=20 ở đây quá nhỏ nên PSI nhiễu), kèm theo dõi `category_acc` để tránh báo động giả.

## 8. Khó khăn và cách xử lý

- **Gemini 429 `RESOURCE_EXHAUSTED` (CP1):** free tier giới hạn 5 request mỗi phút (`generate_content_free_tier_requests, limit: 5`), mà script gọi khoảng 8 lần liên tiếp nên lần chạy đầu bị lỗi. Chờ 1 phút rồi chạy lại thì xong cả 4 ví dụ (log đã che key). Trên Langfuse có thêm trace trùng tên từ lần chạy lỗi, tôi chụp ảnh từ lần chạy thành công.
- **GitHub Actions chưa chạy ở PR #1:** repo là bản fork nên workflow bị tắt cho tới khi bấm nút "I understand my workflows, go ahead and enable them" trong tab Actions.
- **Job bị chặn vì billing:** run `48995571115` báo *"The job was not started because your account is locked due to a billing issue."* (job `fail` sau 2 giây, không chạy bước nào). Sau khi xử lý billing, tôi chạy lại bằng commit rỗng và check pass (run `48997450935`).
- **Lỗi của tôi khi làm B2:** lần chạy `eval --label production --dataset peak` đầu quên `--out` nên ghi đè report baseline `eval-v1-417e8368.json` (tên mặc định giống nhau). Tôi khôi phục file từ git trước khi commit (nguyên vẹn, `ds-a78ab13815`) rồi chạy lại với `--out submission/reports/eval-v1-peak.json`. Hệ quả: Langfuse có thêm một nhóm trace peak trùng lặp; không ảnh hưởng số liệu nộp.
- **`pytest` báo `PermissionError`** ở thư mục tạm `%TEMP%\pytest-of-Lenovo` trên máy local; chạy với `--basetemp` trỏ vào thư mục ghi được thì 37 test đều pass. CI trên GitHub không bị.
- **Codex:** tôi định giao phần code cho Codex nhưng model `gpt-6.3-astra` không dùng được với tài khoản ChatGPT, nên tự viết phần code bằng Claude Code (xem mục 10).

## 9. Tự đánh giá

- Điểm tự chấm theo `RUBRIC.md` (đề xuất, chưa có kết quả test ẩn): C1 10/10 (đủ 4 trace đúng yêu cầu, có giải thích `run_async`); C2 15/15 (test digest công khai và test riêng pass, report v1 khớp khi chạy lại, 2 trace lỗi escalate, giải thích version bất biến); C3 25/25 (test gate pass, có INCONCLUSIVE và FAIL tự tạo, log khớp report, giải thích đủ); C4 20/20 (test release pass, v2 PASS gate, audit `paused` rồi `promoted`, PR xanh); C5 20/20 (hotfix BLOCKED, PR đỏ, nguyên nhân gốc kèm diff, check hỏng, 2 trace; override và rollback đúng quy trình, production cuối là v2); C6 10/10 (đặt tên đúng, đủ file, link và ảnh mở được). Bonus: B1 5, B2 5 (tự đánh giá, test ẩn chưa biết).
- Điều học được nhiều nhất: gate không chỉ là "điểm trên ngưỡng" mà là so với baseline và phải đủ bằng chứng; hotfix của tôi vượt qua mọi check tuyệt đối nhưng bị `score_drop` chặn; và rollback bằng dời nhãn chỉ mất vài giây vì version là bất biến.

## 10. Tài liệu tham khảo

- Tài liệu đã dùng: `README.md`, `RULES.md`, `CHECKPOINTS.md`, `RUBRIC.md`, `SUBMISSION.md` của đề bài; Langfuse Cookbook "Observability for Google ADK"; tài liệu thư viện `google-adk` 2.16.1 và `langfuse` 4.18.0 (đọc trực tiếp mã nguồn đã cài trong `.venv` để xác nhận API `Workflow(edges=...)`, `Langfuse.create_trace_id()`, `create_score`).
- Công cụ AI đã dùng: **Claude Code** (Claude) để lên kế hoạch, viết code cho các TODO (`compute_digest`, `decide`, `decide_and_record`, `StickyRouter`, `psi`, TODO 2–7 của CP1), viết test riêng, thiết kế `v2.yaml`, chạy các lệnh CLI, và soạn thảo báo cáo này từ số liệu thật. Một agent Claude khác (ngữ cảnh mới) được dùng để rà soát độc lập bài nộp. Tôi đã thử giao phần code cho Codex CLI nhưng model yêu cầu không được tài khoản hỗ trợ nên không có dòng code nào do Codex viết. Tôi chịu trách nhiệm với mọi dòng code nộp và đã kiểm tra lại các số liệu trên.
