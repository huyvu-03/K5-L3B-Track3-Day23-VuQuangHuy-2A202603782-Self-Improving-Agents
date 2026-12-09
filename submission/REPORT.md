# Báo cáo quyết định

## Điều kiện đo

| Mục | Ghi nhận |
|---|---|
| Mode và model thực dùng | Cả hai nhánh val chạy offline ở mode mock. Trace ghi model `qwen/qwen3-coder-30b-a3b-instruct` làm định danh cấu hình. |
| Lý do chọn ngưỡng trước val | Giữ ngưỡng khuyến nghị trong mẫu. Trên 40 cặp val, yêu cầu tăng ròng ít nhất 4 tác vụ (10 điểm phần trăm), chấp nhận tối đa 2 tác vụ hồi quy và không chấp nhận hồi quy protected hay lỗi critical. Giới hạn tăng token ở 20% để kiểm soát chi phí và yêu cầu smoke đạt 3/3 để kiểm tra bản đích. Báo cáo p-value và CI để thể hiện độ bất định trên tập val nhỏ, đồng thời dùng mức cải thiện thực tế và giới hạn hồi quy để quyết định, với alpha khai báo là 0,10 và không bật điều kiện ý nghĩa thống kê. |
| Có dùng ứng viên mẫu hoặc sửa tay không | Ứng viên riêng sinh bằng lệnh propose ở mode mock từ submission/idea.json. Giữ nguyên snapshot do lệnh tạo. |

## Bảng từ bằng chứng

Chạy `python run.py report-tables` để sinh bảng sau. Không sửa tay.

<!-- tables:auto -->
| Chỉ số | Kết quả |
|---|---|
| Ứng viên | v1 |
| Tệp thay đổi | system_prompt.md |
| SHA-256 cấu hình v0 | 964ede15b100d6215f1234a16d2165c93deacaf6119de153417ed8f2e63e973c |
| SHA-256 cấu hình ứng viên | f7e99596b76cb81167764dd5727dbd34b0b24d513b8bcf3092871894901e4630 |
| Cụm dev | chunk:edge_empty (3), dedupe:edge_order (3), moving_average:edge_window (3) |
| Dự đoán Δpass | 7.5 pp |
| Dự đoán Δtoken | 5 % |
| Cùng đạt / cải thiện b / hồi quy c / cùng trượt | 18 / 7 / 2 / 13 |
| Hồi quy protected | 1 |
| Δpass | 12,50 pp |
| McNemar exact p | 0,1797 |
| Khoảng tin cậy 90 % | 0,00 đến 25,00 pp |
| Δtoken | 10,99 % |
| Quyết định | REJECT |
| Rollback | v0, smoke 3/3 |
<!-- /tables:auto -->

## Lập luận

| Mục | Phân tích |
|---|---|
| Mỗi câu thêm vào dựa trên bằng chứng dev nào (task_id, bạn thấy gì) | Cả ba issue của dev-chunk-50ce085b3a, dev-chunk-5a0b7d48d0 và dev-chunk-f227677edf yêu cầu từ chối đầu vào rỗng, từ chối kích thước lô không dương và giữ lô cuối chưa đầy. Ở cả ba tác vụ, trace lần 1 ghi test visible đạt và evaluator trượt với tag edge_empty. Câu đầu ưu tiên kiểm tra hai đầu vào không hợp lệ trước khi chia lô. Câu thứ hai giữ yêu cầu về lô cuối với đầu vào hợp lệ. |
| Quyết định là gì, mỗi lý do ứng với ngưỡng nào | `REJECT` (mã thoát 1) vì có 1 hồi quy protected, vượt `max_protected_broken = 0`. Tăng ròng 5 tác vụ đạt mức tối thiểu 4. Hai hồi quy chạm mức tối đa 2, số lỗi critical là 0 và token tăng 10,99%, dưới trần 20%. McNemar exact cho p = 0,1797. PREREG đặt `require_significance = false`. |
| Δpass và Δtoken: dự đoán so với đo thật | v0 đạt 20/40, v1 đạt 25/40. Δpass đo được +12,50 điểm phần trăm, cao hơn dự đoán +7,50 điểm phần trăm đúng 5,00 điểm phần trăm. Δtoken đo được +10,99%, cao hơn dự đoán +5% khoảng 5,99 điểm phần trăm. Trung bình token tăng từ 466,55 lên 517,825 mỗi tác vụ. |
| Bài nào đổi đạt/trượt, thuộc nhóm lỗi nào. Nêu ít nhất một bài bị làm hỏng (c), nếu không có ghi c = 0 | Bảy tác vụ chuyển từ trượt sang đạt gồm bốn ca chunk (`val-chunk-09ac7d7dec`, `val-chunk-0cb759c88b`, `val-chunk-3877a78313`, `val-chunk-aca6163b3d`), một ca normalize_name (`val-normalize-name-9e8f1ddaab`), một ca parse_ts (`val-parse-ts-8ddd7cdd5c`) và một ca round_money (`val-round-money-a9c0827bec`). Hai ca từ đạt thành trượt đều thuộc normalize_name: `val-normalize-name-95239f00a4` và ca protected `val-normalize-name-3840694b19`. |
| Val còn hạn chế gì (ít mẫu, thiên lệch khi chọn ứng viên) | Val chỉ có 40 cặp trên benchmark tổng hợp ở mode mock. Mỗi tác vụ đổi kết quả làm Δpass dịch 2,5 điểm phần trăm và khoảng tin cậy 90% từ 0 đến 25 điểm phần trăm cho thấy độ bất định còn lớn. Ứng viên được chọn để xử lý cụm lỗi lặp trên dev và khóa trước val. Nếu tiếp tục chọn hoặc chỉnh ứng viên dựa trên điểm của tập val này, kết quả trên tập đó có thể đánh giá quá cao khả năng khái quát. |
| Held-out so với val, chưa có thì ghi CHƯA ĐO | **CHƯA ĐO.** Khi có kết quả, so sánh v0 và ứng viên đã khóa trên cùng tác vụ held-out, gồm tăng ròng, số hồi quy và hồi quy protected. |
| Bước tiếp theo và cách kiểm chứng | Giữ v0 đang ACTIVE. Diễn tập rollback đã đạt smoke 3/3, khôi phục đúng checksum state và chặn snapshot không tương thích. Trong một vòng mới, kiểm tra từ dev xem một chỉ dẫn dành cho chunk có thể ảnh hưởng đến các họ tác vụ khác ra sao. Khóa ứng viên và tiêu chí trước khi so sánh theo cặp trên một tập đánh giá mới, chú ý riêng các hồi quy protected trong normalize_name. |
