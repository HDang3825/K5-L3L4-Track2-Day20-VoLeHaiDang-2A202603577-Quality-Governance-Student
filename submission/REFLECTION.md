# Phản tư kỹ thuật

| Nội dung | Ghi nhận |
|---|---|
| Một quyết định kỹ thuật đã đổi sau phép kiểm. Ghi tên phép kiểm và thay đổi. | Khi chạy `test_decide_matrix_8_requests` (CP5), `decide` ban đầu kiểm tra `action == "SELECT"` và `resource == "serving.orders_agent"` nên bị `ACTION_DENIED`; đã sửa thành `"read"` và `"orders_agent"` theo đúng `AccessRequest` của hệ thống. |
| Một giới hạn còn lại và tình huống ảnh hưởng đến kết quả. | Bộ phát hiện PII dựa trên regex nên có thể bỏ sót tên riêng hoặc địa chỉ trong `delivery_note` tự do; cần dựa thêm vào nhãn `classification: restricted` ở hợp đồng để kiểm soát projection. |
| Mức dùng AI theo RULES, công cụ và phần đã dùng nếu có, cùng cách tự kiểm. | Dùng trợ lý AI hỗ trợ tổng hợp thông tin và gợi ý mã nguồn, đã tự kiểm toàn bộ bằng `py run.py all`, `py evaluate.py`, `py run.py submit-check` và `py -m labkit`. |
