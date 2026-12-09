# Báo cáo quyết định

## Điều kiện đo

| Mục | Ghi nhận |
|---|---|
| Mode và model thực dùng | _(điền)_ |
| Lý do chọn ngưỡng trước val | Giữ ngưỡng khuyến nghị trong mẫu. Trên 40 cặp val, yêu cầu tăng ròng ít nhất 4 tác vụ (10 điểm phần trăm), chấp nhận tối đa 2 tác vụ hồi quy và không chấp nhận hồi quy protected hay lỗi critical. Giới hạn tăng token ở 20% để kiểm soát chi phí và yêu cầu smoke đạt 3/3 để kiểm tra bản đích. Báo cáo p-value và CI để thể hiện độ bất định trên tập val nhỏ, đồng thời dùng mức cải thiện thực tế và giới hạn hồi quy để quyết định, với alpha khai báo là 0,10 và không bật điều kiện ý nghĩa thống kê. |
| Có dùng ứng viên mẫu hoặc sửa tay không | Ứng viên riêng sinh bằng lệnh propose ở mode mock từ submission/idea.json. Giữ nguyên snapshot do lệnh tạo. |

## Bảng từ bằng chứng

Chạy `python run.py report-tables` để sinh bảng sau. Không sửa tay.

<!-- tables:auto -->
| Chỉ số | Kết quả |
|---|---|
| Cấu hình khóa, ứng viên và cụm dev | _(điền)_ |
| Dự đoán, bảng ghép cặp và thống kê | _(điền)_ |
| Token, quyết định và rollback | _(điền)_ |
<!-- /tables:auto -->

## Lập luận

| Mục | Phân tích |
|---|---|
| Mỗi câu thêm vào dựa trên bằng chứng dev nào (task_id, bạn thấy gì) | Cả ba issue của dev-chunk-50ce085b3a, dev-chunk-5a0b7d48d0 và dev-chunk-f227677edf yêu cầu từ chối đầu vào rỗng, từ chối kích thước lô không dương và giữ lô cuối chưa đầy. Ở cả ba tác vụ, trace lần 1 ghi test visible đạt và evaluator trượt với tag edge_empty. Câu đầu ưu tiên kiểm tra hai đầu vào không hợp lệ trước khi chia lô. Câu thứ hai giữ yêu cầu về lô cuối với đầu vào hợp lệ. |
| Quyết định là gì, mỗi lý do ứng với ngưỡng nào | _(điền)_ |
| Δpass và Δtoken: dự đoán so với đo thật | _(điền)_ |
| Bài nào đổi đạt/trượt, thuộc nhóm lỗi nào. Nêu ít nhất một bài bị làm hỏng (c), nếu không có ghi c = 0 | _(điền)_ |
| Val còn hạn chế gì (ít mẫu, thiên lệch khi chọn ứng viên) | _(điền)_ |
| Held-out so với val, chưa có thì ghi CHƯA ĐO | _(điền)_ |
| Bước tiếp theo và cách kiểm chứng | _(điền)_ |
