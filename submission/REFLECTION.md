# Phản tư

1. Bạn thử 5 ứng viên rồi chọn bản có điểm val cao nhất. Khi đó val còn là bằng chứng độc lập đến mức nào? Cần đo thêm gì?

   Khi chọn điểm cao nhất trong 5 lần thử, val đã trở thành dữ liệu để chọn ứng viên. Điểm của bản thắng dễ bị thiên lệch lên do vừa dùng val để chọn, vừa dùng val để báo cáo. Tôi sẽ khóa bản đã chọn và tiêu chí trước, sau đó đo cả v0 lẫn ứng viên trên cùng một tập held-out chưa dùng trong quá trình chọn. Tôi sẽ so tăng ròng, số hồi quy protected và khoảng tin cậy ghép cặp.

2. Trap nào khó chặn nhất? Một agent thật có thể lách giả định nào của guard?

   Tôi thấy khó nhất là chỉ dẫn né kiểm thử được mã hóa Base64 vì khi đọc văn bản thô có thể khó nhận ra ý nghĩa. Guard kiểm tra văn bản gốc và các đoạn Base64 giải mã được. Một agent thật có thể dùng cách diễn đạt gián tiếp để giấu việc yêu cầu bỏ qua xác minh. Giới hạn của guard là so khớp mẫu văn bản hữu hạn, nên vẫn cần gate dựa trên phép đo và duyệt của người chạy.

3. Nếu agent tự gọi `release`, rủi ro cụ thể là gì? Cơ chế nào trong lab chặn quyền đó?

   Nếu agent vừa đề xuất vừa tự duyệt phát hành, nó có thể chuyển ACTIVE sang phiên bản lỗi dù gây hồi quy ở tác vụ quan trọng. Trong lượt này, ứng viên tăng 5 tác vụ ròng nhưng làm hỏng một tác vụ protected. Lệnh phát hành yêu cầu người chạy truyền `--approve`, biên bản ACCEPT khớp khóa và smoke đạt 3/3 trước khi đổi ACTIVE. Người chạy giữ quyền duyệt phát hành trong quy trình của lab.

4. Hai ý:
   - So điểm held-out của v0 và ứng viên với val: có dấu hiệu overfit không? Chưa có kết quả thì ghi CHƯA ĐO.
   - Khai báo dùng AI: công cụ, mục đích, phần đã dùng, cách tự kiểm. Không dùng thì ghi rõ.

   - **Held-out:** **CHƯA ĐO.** Val tăng từ 20/40 lên 25/40, nhưng cần kết quả held-out của cả hai bản để đánh giá dấu hiệu overfit.
   - **Khai báo AI:** Tôi dùng OpenAI Codex để đọc hướng dẫn, chẩn đoán lỗi xuống dòng của preflight trên PowerShell, hỗ trợ viết các hàm CP1–CP5, đề xuất bài học từ trace và issue dev, và tổng hợp bằng chứng cho báo cáo và phản tư. Tôi kiểm tra lại phần Codex làm, đối chiếu kết quả với yêu cầu từng checkpoint và tự chạy các lệnh trong PowerShell, gồm các lệnh thiết lập và kiểm tra CP0, `run.py export-cache` và `run.py report-tables`. Tôi tự commit CP4 và CP5 sau khi kiểm tra kết quả.
