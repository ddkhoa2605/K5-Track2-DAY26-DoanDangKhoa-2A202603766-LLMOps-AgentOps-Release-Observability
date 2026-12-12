# Báo cáo cá nhân · Day26 Release gate: DoanDangKhoa-2A202603766

> Số liệu trong báo cáo lấy từ report JSON, `release/audit_log.jsonl`, `release/registry.json` và trace Langfuse của chính các lần chạy của tôi. Giờ trong log là UTC, GMT+7 bằng UTC cộng 7 giờ.

## 1. Thông tin

- Họ tên: Doan Dang Khoa
- MSSV (trùng `student.yaml`): 2A202603766
- Email: 26ai.khoadd@vinuni.edu.vn
- Link repository: https://github.com/ddkhoa2605/K5-Track2-DAY26-DoanDangKhoa-2A202603766-LLMOps-AgentOps-Release-Observability
- Dataset version (in ra khi chạy `eval`): `ds-a78ab13815` (20 ticket, trong đó 11 ticket cần tra cứu đơn). Dữ liệu cao điểm: `ds-3c6c7543e3`.
- Hệ điều hành / Python: Windows 11, Python 3.11.9 (venv `.venv`). Langfuse Cloud region US.

CP0, phần cần hiểu: bộ ticket và lỗi hotfix được chọn theo MSSV nên số liệu, trace và lỗi của mỗi học viên khác nhau, chép bài của nhau sẽ lộ ngay. Mock LLM cho kết quả cố định theo ticket id, vì vậy coach chạy lại với cùng MSSV sẽ ra đúng số liệu. Tôi tự kiểm tra bằng cách chạy lại `eval` bundle v1 trong process và nhận lại đúng metric của report đã nộp (score 0.816667).

## 2. CP1: Trace agent ADK

| Ví dụ | Trace id | Ảnh |
|---|---|---|
| Example 1 (span tool `say_hello`) | `823c1c078bdd46b6c0b27ec8baea9819` | [cp1-trace-example1.png](../../submission/evidence/cp1-trace-example1.png) |
| Example 2 (tên/tag/metadata) | `2178ab212e2eb26edf0ce00a1ac3b17e` | [cp1-trace-named.png](../../submission/evidence/cp1-trace-named.png) |
| Example 3 (span từng agent) | `6837f1ad85847f67ef2029436e94d112` | [cp1-trace-pipeline.png](../../submission/evidence/cp1-trace-pipeline.png) |
| Example 4 (score) | `e1333ac7dfd6f60bb79108395df13b95` | [cp1-trace-score.png](../../submission/evidence/cp1-trace-score.png) |

- Example 1: cây span `invocation [hello_app] → agent_run [hello_agent] → call_llm, say_hello, call_llm`, output là `Hello Langfuse 👋`.
- Example 2: có tag `google-adk` và `cookbook`, metadata `example = named-trace`, user `2A202603766`.
- Example 3: `invoke_workflow research_pipeline` có hai span riêng là `agent_run [researcher]` (3.49s) và `agent_run [writer]` (4.63s). Writer tóm tắt đúng nội dung researcher tìm được, truyền qua session state `research_findings`.
- Example 4: score `user-feedback` = 1.00 (NUMERIC), comment "The answer was helpful.", gắn vào trace `adk-request`.
- Vì sao Example 2 phải dùng `run_async()`: `propagate_attributes(...)` đặt tên trace, tag và metadata vào OTel context của đoạn code đang chạy. `runner.run()` là bản đồng bộ, chạy generator ở luồng hoặc event loop riêng, nên context đó không theo sang nơi sinh span và attributes không vào span. `run_async()` chạy trong cùng task asyncio nên giữ được context. Trace `2178ab21…` vì thế có đủ tên, tag và metadata (xem ảnh), còn Example 1 gọi `run()` và không có tag.
- Lần chạy đầu bị lỗi 429, xem mục 8.

## 3. CP2: Release unit và baseline

- Digest của v1: `sha256:417e8368e80dc27a` (đăng ký thành version 1, gắn nhãn `production`).
- Trường nằm trong digest là `model`, `params`, `prompt`, `tools`. Các trường `name`, `description`, `commit_message` không nằm trong digest. Chỉ bốn trường đầu quyết định hành vi của trợ lý, còn sửa mô tả hay commit message thì hành vi giữ nguyên, nên không nên tạo ra một bản phát hành mới. Đổi một tham số (ví dụ temperature 0.2 thành 0.3) thì digest phải khác, để rollback khôi phục đúng thứ đã chạy. Digest cũng không phụ thuộc thứ tự key vì tôi băm JSON đã chuẩn hóa bằng `sort_keys=True`.
- Metric baseline v1 ([eval-v1-417e8368.json](../../submission/reports/eval-v1-417e8368.json)): n=20, judge_coverage 100%, score 81.7% (category 90.0%, priority 80.0%, escalate 75.0%), json_valid 95.0%, tool_error 0.0%, p95 1082 ms, cost/item $0.000064.
- Field yếu nhất là `escalate` (75%). Hai trace minh họa, ở đó mô hình báo `escalate: true` trong khi gold là `false` (escalate thừa):
  - T010 (đơn LX578985 trễ 2 ngày), trace `8a69d4b4c8a641cfaf30882736fdc53f`, [ảnh](../../submission/evidence/cp2-trace-escalate-T010.png), output `escalate: true`.
  - T054 (đổi địa chỉ sang Đà Nẵng nhưng đơn vẫn đi về địa chỉ cũ), trace `37eff70f515d59cd2b7d2961f7b6c001`, [ảnh](../../submission/evidence/cp4-trace-v1.png), output `escalate: true`.
  - Ngoài ra có T008 (giao nhầm địa chỉ ở Hải Phòng), trace `4ddfb9a2f9d2a036a915b5d3ed15418d`. [Ảnh metadata](../../submission/evidence/cp2-trace-escalate-T008-metadata.png) ghi `version v1-417e8368`.
  - Ảnh lọc theo version: [cp2-langfuse-filter-v1.png](../../submission/evidence/cp2-langfuse-filter-v1.png) (`version:*v1-417e8368*`).
- Sửa `v1.yaml` sau khi đã đăng ký: tôi đổi temperature từ 0.2 sang 0.3 rồi chạy `eval --label production`. CLI từ chối với lỗi *"File release/bundles/v1.yaml đã bị sửa sau khi đăng ký: digest sha256:f749318531a3be89 khác sha256:417e8368e80dc27a trong registry"* và thoát với mã 1 ([log](../../submission/evidence/cp2-edit-v1-error.txt)). Sau đó tôi hoàn tác bằng `git checkout`. Việc chặn này là đúng vì version phải bất biến. Nếu v1 bị sửa tại chỗ, nhãn `production` sẽ trỏ tới một thứ khác với thứ đã eval và đăng ký, và rollback về v1 sẽ không khôi phục hành vi cũ. Muốn đổi thì phải tạo bundle mới.

## 4. CP3: Eval gate

- Lần INCONCLUSIVE: tôi chạy `eval --bundle release/bundles/v1.yaml --limit 10` rồi `gate` với baseline đầy đủ. Kết quả INCONCLUSIVE (exit 2) với lý do `candidate: n=10 < min_samples=15` ([log](../../submission/evidence/cp3-gate-inconclusive.txt)). Candidate lần này là chính v1 chạy trên 10 ticket (score 80.0%, escalate 70.0%).
- Lần dùng bundle trong `scratch/`: `scratch/v1-temp.yaml` là v1 với temperature 0.9, kết quả FAIL (exit 1). Score 68.3% (category 85%, priority 60%, escalate 60%). Check `score_drop` = 0.1333 > 0.02 bị hỏng, bốn check còn lại đạt (json_valid 0.95, tool_error 0.0, p95 ratio 1.0, cost ratio 1.0) ([log](../../submission/evidence/cp3-gate-scratch.txt)). Temperature cao làm giảm độ chính xác ở priority và escalate nhưng chưa làm hỏng JSON hay tăng chi phí, nên chỉ check so với baseline mới thấy.
- INCONCLUSIVE khác FAIL: FAIL là đã đủ bằng chứng và bản mới kém hơn. INCONCLUSIVE là chưa đủ bằng chứng để kết luận, do n quá nhỏ hoặc judge chưa chấm đủ. Nó không được coi là PASS vì "chưa thấy lỗi" khác với "đã chứng minh không có lỗi". Với n=10, vài ticket sai là đủ làm lệch số liệu. Ở CP4, `--judge-timeout 0.3` làm coverage còn 80% < 90%, gate trả INCONCLUSIVE và release bị `paused`.
- Vì sao `score_drop` so với baseline: hotfix ở CP5 có score 83.3%, vẫn cao hơn bất kỳ sàn tuyệt đối hợp lý nào (ví dụ 80%) nhưng thấp hơn baseline v2 (88.3%) đúng 5 điểm. Chỉ khi so với baseline đang chạy mới bắt được kiểu tụt vài điểm mà vẫn trên ngưỡng.

## 5. CP4: Candidate và phát hành

- Trong `v2.yaml` tôi giữ `logix-mini`, temperature 0.2, max_tokens 256 và tools, rồi thêm vào prompt ba phần: luật `escalate` (true khi có khách VIP, hàng giá trị cao hoặc khiếu nại lặp lại), định nghĩa P1/P2/P3 và một ví dụ. Mục tiêu là `escalate` (field yếu nhất, 75%) và `priority` (80%).
- Metric v1 so với v2 (report gate của lần promote `rel-efc76e4ef7`):

| Metric | v1 | v2 |
|---|---|---|
| score | 81.7% | 88.3% |
| category / priority / escalate | 90% / 80% / 75% | 95% / 90% / 80% |
| json_valid | 95.0% | 95.0% |
| p95 latency | 1082 ms | 1142 ms (ratio 1.0549, giới hạn 1.3) |
| cost / item | $0.000064 | $0.000086 (ratio 1.3438, giới hạn 2.0) |

  Field `escalate` chỉ tăng từ 75% lên 80%, tức một ticket trên 20. Phần tăng score chủ yếu đến từ priority (thêm 10 điểm) và category (thêm 5 điểm). Cỡ mẫu 20 quá nhỏ nên tôi không kết luận chắc cho từng field.
- Đánh đổi cost và latency: prompt dài hơn nên chi phí tăng 34.4% và p95 tăng 5.5%, vẫn trong giới hạn của policy (cost tối đa 2.0 lần, p95 tối đa 1.3 lần). `json_valid` của cả v1 và v2 đều đúng bằng ngưỡng 0.95, nên check này chỉ qua nhờ quy tắc bằng ngưỡng được tính là đạt, và dư địa của nó bằng 0.
- Release `paused` rồi `promoted`: `rel-099976ac5b` (judge-timeout 0.3, coverage 80% < 90%, gate INCONCLUSIVE nên `paused`, production giữ v1), sau đó `rel-efc76e4ef7` (gate PASS nên `promoted`, production thành v2). Bằng chứng: [paused](../../submission/evidence/cp4-release-paused.txt), [promoted](../../submission/evidence/cp4-release-promoted.txt), cùng report `submission/reports/rel-099976ac5b-*.json` và `rel-efc76e4ef7-*.json`.
- PR có check xanh: https://github.com/ddkhoa2605/K5-Track2-DAY26-DoanDangKhoa-2A202603766-LLMOps-AgentOps-Release-Observability/pull/1 (check `eval-gate` pass, [ảnh](../../submission/evidence/cp4-pr-green.png)). PR này đã merge vào `main`.
- So sánh trace v1 và v2 trên cùng ticket T054: v1 là `37eff70f515d59cd2b7d2961f7b6c001` (version `v1-417e8368`, `escalate: true`, field_accuracy 0.67), v2 là `2999f1d4117a823c161d774cabca3721` (version `cand-5683f3ac`, `escalate: false`, field_accuracy 1.00). Xem [ảnh so sánh](../../submission/evidence/cp4-trace-v1-vs-v2.png) và [metadata](../../submission/evidence/cp4-trace-v1-vs-v2-metadata.png). Ticket này ghi khách VIP nhưng gold là `escalate=false`, nên tôi không giải thích việc v2 đúng ở đây bằng luật VIP. Nó chỉ là một ticket đổi từ sai sang đúng.

## 6. CP5: Báo cáo sự cố hotfix

Timeline (UTC, GMT+7 bằng UTC cộng 7 giờ):

| Giờ (UTC) | Sự kiện | Release id |
|---|---|---|
| 16:53 | PR #1 (v2) merge vào `main`, production là v2 | `rel-efc76e4ef7` |
| 16:54 | Mở PR #2 thêm `v3-hotfix.yaml`, check `eval-gate` đỏ (`score_drop` 0.0500 > 0.02) | (không có) |
| 16:58:19 | `release` hotfix cho kết quả BLOCKED, production giữ v2 | `rel-3608c7d339` |
| 16:58:31 | Sales ép lên, chạy `release --override emergency-promotion-v1` (ticket INC-2612), kết quả OVERRIDE-PROMOTED, production thành v3 | `rel-9a7f0118fb` |
| 16:58:32 | `eval --label production` cho thấy regression trên Langfuse (score 83.3%) | (không có) |
| 16:58:45 | `rollback --to-version 2` (ticket INC-2613), kết quả ROLLED-BACK, production về v2 | `rel-9a205fae2e` |

- Thay đổi trong hotfix (`diff` với v2): chỉ trường pinned `params` đổi, `temperature` từ 0.2 lên 1.0 còn `max_tokens` giữ 256. Commit message của đồng nghiệp là "Câu trả lời tự nhiên, bớt máy móc cho đội CSKH" ([log diff](../../submission/evidence/cp5-diff-v2-v3.txt)). Digest của v3 là `sha256:717da3962e0512ce`.
- Nguyên nhân gốc và chuỗi bằng chứng: `temperature` tăng từ 0.2 lên 1.0 làm mô hình kém chính xác hơn ở cả ba field. Trong trace, v3 mang `version v3-717da396` và `temperature 1.0`, field_accuracy là 0.67. T041, trace `d5b0aa68cc916bcccd904fcee10cf996`, trả `priority: P3` (v2 trả đúng, trace `dad777b31647a17efdddd6a951cd99fa`). T054, trace `bb09c58c9056ce337b7e934d67530ab5`, trả `escalate: true` (v2 trả đúng, trace `7698e2760deb3b2cddfe8bc699e652af`). Ở phía gate, check `score_drop` hỏng với giá trị 0.0500 so với ngưỡng 0.02: score giảm từ 88.3% xuống 83.3%, trong đó category từ 95 xuống 90, priority từ 90 xuống 85, escalate từ 80 xuống 75. Ảnh: [PR đỏ](../../submission/evidence/cp5-pr-red.png), [trace 1](../../submission/evidence/cp5-trace-hotfix-1.png) và [metadata](../../submission/evidence/cp5-trace-hotfix-1-metadata.png), [trace 2](../../submission/evidence/cp5-trace-hotfix-2.png) và [metadata](../../submission/evidence/cp5-trace-hotfix-2-metadata.png).
- Nếu policy chỉ có ngưỡng tuyệt đối thì lỗi này không bị bắt. Hai check tuyệt đối đều đạt: `json_valid_rate` 0.95 >= 0.95 và `tool_error_rate` 0.0 <= 0.05. P95 ratio 0.9981 và cost ratio 1.0 cũng đạt. Chỉ check tương đối `score_drop` (0.0500 > 0.02) bắt được hotfix, và nếu thiếu nó thì v3 đã được promote.
- Override: reason là "Sales ép phát hành tối nay, chấp nhận rủi ro tạm thời", ticket `INC-2612`, tên override `emergency-promotion-v1` (có trong `allowed_overrides`). Theo tôi override cần được kiểm soát như sau: bắt buộc có reason và ticket (code đã raise `ValueError` nếu thiếu, không ghi audit và không promote), chỉ người on-call hoặc lead được dùng, cần người thứ hai duyệt, có thời hạn (tự rollback nếu sau X giờ chưa có đánh giá bổ sung), tự động chạy eval theo dõi ngay sau khi override và báo vào kênh sự cố, và mọi override đều nằm trong audit log để rà soát sau.
- Rollback: lệnh `python src/run.py rollback --to-version 2 --reason "..." --ticket INC-2613`, mất 2.14 giây (từ 16:58:43 đến 16:58:45), không chạy eval và không build hay deploy lại ([log](../../submission/evidence/cp5-rollback-status.txt)). Cách này nhanh hơn rollback code vì chỉ dời nhãn `production` sang một version đã đăng ký với digest bất biến, không phải revert commit, build lại, chạy CI rồi deploy.
- Phòng ngừa: giữ check tương đối `score_drop` vì nó đã chặn được hotfix, thêm một bước review riêng khi `temperature` đổi quá một mức nào đó, tăng cỡ mẫu (n=20 rất nhỏ), cấm override khi chưa có người thứ hai duyệt, bắt buộc mở PR cho mọi thay đổi bundle và theo dõi production sau mỗi lần promote.
- PR có check `eval-gate` đỏ: https://github.com/ddkhoa2605/K5-Track2-DAY26-DoanDangKhoa-2A202603766-LLMOps-AgentOps-Release-Observability/pull/2 (không merge).

## 7. Bonus

- B1, canary: tôi cài `StickyRouter.assign` và `abort`, và viết [tests/test_my_canary.py](../../tests/test_my_canary.py) với 5 test. Test thứ nhất kiểm tra cohort của các session đã gán không đổi khi tăng tỉ lệ từ 5 lên 25 rồi 50. Test thứ hai sẽ fail nếu `assign` bốc thăm lại ở mỗi lượt: session đang ở stable lúc 5% mà có bucket dưới 50 phải vẫn ở stable khi tỉ lệ lên 50%. Tôi đã kiểm chứng bằng một bản `assign` cố ý sai và có 3 test fail. Test thứ ba kiểm tra session mới theo tỉ lệ hiện tại. Test thứ tư kiểm tra `abort` trả về danh sách session canary đã sắp xếp, đưa `canary_percent` về 0, session mới đi stable và session cũ giữ cohort để drain. Test thứ năm kiểm tra `end_session` giải phóng assignment. Hash ổn định theo session_id vẫn chưa đủ vì bucket của một session không đổi, nhưng ngưỡng so sánh `bucket < canary_percent` thì đổi khi tăng tỉ lệ. Nếu mỗi lượt lại đánh giá theo tỉ lệ hiện tại, session có bucket nằm giữa tỉ lệ cũ và mới sẽ chuyển từ stable sang canary giữa hội thoại. Vì vậy phải lưu cohort ngay ở lần gán đầu.
- B2, drift: `python src/run.py drift` cho PSI = 0.8941, ở mức `drift` ([log](../../submission/evidence/b2-drift.txt)). `giao_tre` tăng từ 20.0% lên 57.5%, `hang_hong` giảm từ 25% xuống 5%, `sai_dia_chi` giảm từ 35% xuống 17.5%. Khi chạy `eval --label production --dataset peak` (v1, dataset `ds-3c6c7543e3`), score là 78.3% (so với 81.7% trên dữ liệu thường), category 80% (so với 90%), priority 80%, escalate 75%, json_valid 100% ([report](../../submission/reports/eval-v1-peak.json)). Như vậy metric của production đổi dù bundle không đổi, vì đầu vào đã khác. Ngưỡng cảnh báo tôi đề xuất: PSI dưới 0.1 là ổn định, từ 0.1 là theo dõi, trên 0.2 là báo động. Chỉ gửi cảnh báo khi PSI vượt ngưỡng ở ít nhất 2 cửa sổ liên tiếp và mỗi cửa sổ có từ 100 đến 200 ticket trở lên (n=20 ở đây quá nhỏ nên PSI nhiễu), đồng thời theo dõi thêm `category_acc` để tránh báo động giả.

## 8. Khó khăn và cách xử lý

- Gemini báo 429 `RESOURCE_EXHAUSTED` ở CP1: free tier giới hạn 5 request mỗi phút (`generate_content_free_tier_requests, limit: 5`), trong khi script gọi khoảng 8 lần liên tiếp nên lần chạy đầu bị lỗi. Tôi chờ 1 phút rồi chạy lại và cả 4 ví dụ chạy xong (log đã che key). Langfuse có thêm trace trùng tên từ lần chạy lỗi, tôi chụp ảnh từ lần chạy thành công.
- Lỗi của tôi khi làm B2: ở lần chạy đầu, `eval --label production --dataset peak` quên `--out` nên ghi đè report baseline `eval-v1-417e8368.json` (tên mặc định giống nhau). Tôi khôi phục file từ git trước khi commit (nguyên vẹn, `ds-a78ab13815`) rồi chạy lại với `--out submission/reports/eval-v1-peak.json`. Hệ quả là Langfuse có thêm một nhóm trace peak trùng lặp, còn số liệu nộp không bị ảnh hưởng.
- `pytest` báo `PermissionError` ở thư mục tạm `%TEMP%\pytest-of-Lenovo` trên máy local. Khi chạy với `--basetemp` trỏ vào một thư mục ghi được thì cả 37 test đều pass. CI trên GitHub không gặp lỗi này.

## 9. Tự đánh giá

- Điểm tự chấm theo `RUBRIC.md` (đề xuất, chưa có kết quả test ẩn): C1 10/10, C2 15/15, C3 25/25, C4 20/20, C5 20/20, C6 10/10, bonus B1 5 và B2 5. Lý do ngắn gọn cho từng phần: C1 có đủ 4 trace và giải thích `run_async`. C2 có test digest công khai và test riêng đều pass, report v1 chạy lại khớp, 2 trace lỗi `escalate` và giải thích về version bất biến. C3 có test gate pass, có lần INCONCLUSIVE và lần FAIL tự tạo, log khớp report. C4 có test release pass, v2 PASS gate, audit `paused` rồi `promoted` và PR xanh. C5 có hotfix bị BLOCKED, PR đỏ, nguyên nhân gốc kèm diff, check hỏng và 2 trace, override và rollback đúng quy trình, production cuối cùng là v2. C6 có tên repo và tên file đúng, đủ file, link và ảnh mở được. Phần bonus tôi chưa biết kết quả test ẩn nên điểm ở đó chỉ là ước lượng.
- Điều tôi học được nhiều nhất là gate phải so bản mới với baseline và đòi đủ bằng chứng thì mới cho đi tiếp, chỉ vượt ngưỡng tuyệt đối là chưa đủ. Hotfix của tôi qua mọi check tuyệt đối mà vẫn bị `score_drop` chặn. Rollback chỉ mất vài giây vì version là bất biến.

## 10. Tài liệu tham khảo

- Tài liệu đã dùng: `README.md`, `RULES.md`, `CHECKPOINTS.md`, `RUBRIC.md`, `SUBMISSION.md` của đề bài; Langfuse Cookbook "Observability for Google ADK"; tài liệu thư viện `google-adk` 2.16.1 và `langfuse` 4.18.0 (đọc trực tiếp mã nguồn đã cài trong `.venv` để xác nhận API `Workflow(edges=...)`, `Langfuse.create_trace_id()`, `create_score`).
- Công cụ AI đã dùng: Claude Code (Claude) để hướng dẫn làm lab, soạn todo list, kiểm tra các phần đã làm đúng chưa, còn xót file nào không, review lần cuối
