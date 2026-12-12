# Dự phòng thủ công cho CSDL Q1

**Trạng thái:** đã viết lệnh và sao lưu Q1; **chưa khôi phục trên TD và chưa thử đăng nhập**. Chưa được ghi vào báo cáo là đã có dự phòng.

## Dùng khi nào

SQL Server của máy Q1 hỏng hoặc bị tắt, máy chạy web/API và máy TD vẫn chạy. Q1 là cơ sở xác thực, nên không có bản dự phòng thì không ai đăng nhập được.

## Không làm được gì

- Không tự chuyển: phải có người chạy lệnh.
- Mất mọi thay đổi ở Q1 sau lần sao lưu cuối.
- Dữ liệu ghi trong lúc dự phòng **không tự quay về Q1**. Chỉ dùng để đăng nhập và xem, không tạo dữ liệu mới.
- Không sửa được môn học (bản dự phòng không phải Publisher). Chuyển cơ sở không đi bằng 2PC vì Linked Server nằm ở máy Q1.
- Không giúp được khi hỏng cả máy chạy web/API, hoặc khi máy TD cũng tắt.
- Đây không phải tính sẵn sàng cao (HA) của SQL Server.

## Chuẩn bị (làm trước, khi Q1 còn chạy)

1. Trên máy Q1, sao lưu bằng SSMS:

   ```sql
   BACKUP DATABASE QLTTNN_Q1 TO DISK = N'C:\Users\Public\Documents\QLTTNN_Q1_duphong.bak'
     WITH COPY_ONLY, INIT, CHECKSUM, COMPRESSION;
   ```

2. Chép file `.bak` sang đúng đường dẫn đó trên máy TD. File chứa dữ liệu học viên và mật khẩu đã băm: chép trực tiếp (USB hoặc chia sẻ qua ZeroTier), hoặc nén có mật khẩu trước khi gửi. Không đưa vào Git. Chép xong thì xóa file trong `Public` ở cả hai máy.
3. Trên máy TD, khôi phục thành CSDL `QLTTNN_Q1_DUPHONG` và cấp quyền cho login mà API dùng để vào TD. Script có sẵn login thật được giữ ngoài Git.

Muốn dữ liệu dự phòng mới hơn thì làm lại ba bước.

## Khi Q1 hỏng

1. Đóng cửa sổ đang chạy API.
2. Trong `src/api`:

   ```powershell
   .\.venv\Scripts\python.exe run_duphong.py
   ```

   Lệnh từ chối chạy nếu SQL Server Q1 còn mở cổng, để tránh ghi vào hai bản cùng lúc. Lệnh không chạy các tiến trình đồng bộ nền.
3. Mở web như bình thường và đăng nhập lại.

## Quay về Q1

Bật lại SQL Server Q1, dừng lệnh dự phòng, chạy `run-local.ps1`.

## Việc còn lại để ghi là đã kiểm chứng

- [ ] Khôi phục trên TD thành công.
- [ ] Tắt SQL Server Q1, chạy `run_duphong.py`, đăng nhập Admin Big được.
- [ ] Bật lại Q1, chạy `run-local.ps1`, đăng nhập và nhân bản môn học bình thường.
