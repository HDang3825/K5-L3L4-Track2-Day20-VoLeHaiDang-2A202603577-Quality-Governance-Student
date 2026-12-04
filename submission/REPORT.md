# Báo cáo công bố orders

Trả lời năm câu R7 bằng kết quả của chính lần chạy đã nộp. Mỗi câu 3–6 câu văn, toàn báo cáo tối đa 2 trang. Nêu số đo hoặc ID, đường dẫn và cơ chế tạo kết quả.

Giữ các tiêu đề và viết câu trả lời ngay dưới dòng nguồn số liệu.

## R1 · Chất lượng và đối soát

Trên dữ liệu tích hợp, từng chiều có bao nhiêu đơn vị lỗi và action nào được áp dụng? Rule nào dùng `WARN` thay cho `HOLD`, và điều gì xảy ra nếu đổi mức? Vì sao Gold so theo nhóm? Dẫn chênh lệch O-1042.

Nguồn số liệu: `results/quality.json` (khóa `integration`), `results/integration.json`, `results/gate.json` (`hold.order_diffs`).

Trên dữ liệu `integration` (`results/quality.json`), số đơn vị lỗi và action từng chiều là: `Q01` (32/4054, `HOLD`), `Q02` (8/2000, `HOLD`), `Q03` (9/4252, `QUARANTINE`), `Q04` (27/4252, `QUARANTINE`), `Q05` (162/4090, `WARN`), và `Q06` (60/4252, `PASS`). Rule `Q05` dùng `WARN` thay cho `HOLD` vì trùng khóa nguồn đã được xử lý ở cổng Silver; nếu đổi sang `HOLD`, mọi batch có replay sẽ bị chặn công bố. Gold đối soát theo nhóm (`cutoff_utc`, `order_date_utc`, `region`, `currency`) để phát hiện lệch tổng hợp ngay cả khi từng dòng hợp lệ; ở ca `hold` (`results/gate.json`), đơn `O-1042` lệch `silver_vnd = 240000` so với `candidate_vnd = 480000` nên giữ nguyên `gold-prev`.

## R2 · Nguồn đối chứng

Chỉ ra một đơn cụ thể bị Q01 bắt nhưng qua Q04. Vì sao validity chưa đủ để bảo đảm accuracy và hệ thật cần nguồn đối chứng gì?

Nguồn số liệu: `results/quarantine.jsonl` (dòng `rule_id` = `Q01`), `data/integration/order_events.jsonl` (đọc dòng theo `raw_ref`), `data/integration/payments_ledger.csv`.

Bản ghi `orders:2:369` (`order_events.jsonl#L370` trong `results/quarantine.jsonl`) bị `Q01` gắn `ACCURACY_MISMATCH` dù vẫn qua `Q04` vì kiểu và miền giá trị (`amount_vnd` nguyên không âm, `currency = VND`, `status` hợp lệ) đều đúng chuẩn. Điều này cho thấy validity chỉ kiểm tra hình thức nội tại của bản ghi chứ không bảo đảm accuracy so với thực tế giao dịch. Hệ thống thật cần đối chứng với nguồn sự thật độc lập như `payments_ledger.csv` hoặc sao kê cổng thanh toán theo `(order_id, source_seq)`.

## R3 · Hợp đồng và RACI

Giải thích ba kết quả bằng reason trong JUnit. Đề xuất version, thời gian giữ song song hai cột và người duyệt khi đổi `status` sang `order_status`. Ghi một dòng RACI từ ownership, có đúng một A. Nếu làm S2, đối chiếu với datacontract-cli.

Nguồn số liệu: `results/ci/results.xml`, `results/ci/summary.json`, `contracts/ownership.yaml`.

Ba ca trong `results/ci/summary.json` và `results/ci/results.xml` cho kết quả: `minor_rename` bị `BLOCK` (`BREAKING_REQUIRES_MAJOR`), `major_unapproved` bị `BLOCK` (`MISSING_CONSUMER_APPROVAL`), và `major_approved` đạt `PASS` (`MIGRATION_VERIFIED`). Khi đổi `status` sang `order_status`, cần nâng lên version `2.0.0`, giữ song song hai cột tối thiểu 14–30 ngày để consumer chuyển đổi, và yêu cầu đủ phê duyệt từ các consumer bắt buộc trong `contracts/ownership.yaml` kèm SHA-256 của candidate. Theo RACI từ `ownership.yaml`: `data-platform` chịu trách nhiệm thực thi (R), `orders-owner` phê duyệt cuối cùng (A), `analytics` và `support-agent` được tham vấn/thông báo (C/I).

## R4 · Lineage và độ phủ

Nêu run ID thật của `normalize_orders` và đường tới `serving.orders_agent/order_status`. Coverage 2/3 cho phép kết luận gì về view và cần sự kiện nào để xác nhận?

Nguồn số liệu: `results/lineage/deck/events.jsonl`, `results/lineage/deck/impact.json`, `results/lineage/full/impact.json`.

Run ID của `normalize_orders` trong `results/lineage/deck/events.jsonl` là `7924f02e-8cad-5692-bb04-7b3993fccb16`, nối từ `raw.orders/status` → `bronze.orders/status` → `silver.orders/status` → `serving.orders_agent/order_status`. Độ phủ `2/3` ở `deck` (`results/lineage/deck/impact.json`) chỉ cho phép kết luận `POSSIBLE_IMPACT` đối với `serving.orders_agent/order_status` vì thiếu cạnh cuối từ Silver lên view. Để xác nhận `CONFIRMED_IMPACT` như ở `full` (`3/3` trong `results/lineage/full/impact.json`), cần phát thêm sự kiện `COMPLETE` của job `publish_orders_agent` mang `columnLineage` facet đầy đủ.

## R5 · Quyền đọc và lưu giữ

Đối chiếu một allow và một deny theo request ID. Nêu một ca detector báo nhầm hoặc bỏ sót, hoặc ghi rõ kết quả quan sát nếu không có lỗi. Nhãn hợp đồng bảo vệ gì khi detector bỏ sót? Dựa trên Luật 91/2025/QH15 và Nghị định 356/2025/NĐ-CP, trường nào cần bảo vệ, view đáp ứng đến đâu và đề xuất giữ quarantine bao lâu? Dẫn điều khoản theo [LEGAL_NOTES](../docs/LEGAL_NOTES.md).

Nguồn số liệu: `results/audit.jsonl`, `results/access.json`, `results/pii.json` (`errors`), `docs/LEGAL_NOTES.md`.

Trong `results/audit.jsonl` và `results/access.json`, `req-01` (`ALLOW / ALLOW_REGION`) thực thi 1 truy vấn SQL có tham số vùng từ registry, còn `req-03` (`DENY / REGION_DENIED`) bị từ chối với 0 truy vấn SQL. Bộ phát hiện PII đạt 0 lỗi trên tập kiểm (`errors = []` trong `results/pii.json`); khi detector bỏ sót chuỗi tự do, nhãn `restricted` trong `contracts/customers.odcs.yaml` vẫn bảo vệ cột định danh bằng cách loại khỏi projection hoặc che trước khi trả về. Theo Luật 91/2025/QH15 và Nghị định 356/2025/NĐ-CP (`docs/LEGAL_NOTES.md`), các trường `full_name`, `email`, `phone`, `national_id` là dữ liệu cá nhân cần bảo vệ; view `serving.orders_agent` đã che `email` (`masked_email`), lọc theo vùng và loại bỏ các trường định danh trực tiếp, còn dữ liệu `quarantine` chỉ nên lưu giữ có thời hạn ngắn (ví dụ 30 ngày) để xử lý sự cố rồi xóa/ẩn danh hóa.
