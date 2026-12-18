# TC-CON-01 làm trực tiếp trên SSMS (Q1)

Cho thấy bằng mắt hai phiên cùng giành chỗ cuối của một lớp: phiên sau **đứng chờ**, rồi bị từ chối, sĩ số không vượt sức chứa. Chỉ chứng minh cơ chế khóa của SQL Server; phần kiểm tra học viên, đăng ký trùng và tạo học phí nằm trong API nên vẫn dựa vào [kết quả chạy chương trình](../2026-11-27-site-that/README.md).

## Các bước

1. Mở 2 cửa sổ New Query (thêm cửa sổ thứ 3 nếu muốn chụp phiên bị chặn), cùng nối vào máy Q1.
2. Chạy [00-chuan-bi.sql](00-chuan-bi.sql) một lần (tạo lớp `Q1-LH-DEMO01`, sức chứa 1).
3. Cửa sổ 1, [01-cua-so-1.sql](01-cua-so-1.sql): chạy **khối A** (không commit).
4. Cửa sổ 2, [02-cua-so-2.sql](02-cua-so-2.sql): chạy **khối A** → đứng chờ (vòng xoay "Executing"). Có thể chạy [03-xem-ai-dang-cho.sql](03-xem-ai-dang-cho.sql) ở cửa sổ 3 để chụp cột "bị chặn bởi phiên".
5. Cửa sổ 1: chạy **khối B** (`COMMIT`). Cửa sổ 2 chạy tiếp và ra "TỪ CHỐI: lớp đã đủ sĩ số".
6. Cửa sổ 2: chạy **khối B**. Sĩ số cuối: 1/1.
7. Chạy [99-don-dep.sql](99-don-dep.sql) để xóa lớp thử.

**Lưu ý:** luôn bôi đen đúng khối cần chạy trước khi F5. Bấm F5 khi chưa bôi đen sẽ chạy cả file, `COMMIT` chạy luôn và cửa sổ 2 không còn phải chờ (khi đó chỉ là chạy tuần tự, không phải đồng thời).

## Đã thử trước (16/12/2026)

Chạy cùng các lệnh bằng hai kết nối riêng trên Q1 thật: phiên 2 đứng chờ 4 giây (đến khi phiên 1 commit), sau đó đọc được 1/1 và `UPDATE` cập nhật 0 dòng (bị từ chối); sĩ số cuối 1/1; lớp thử đã xóa. Chưa chụp ảnh SSMS.
