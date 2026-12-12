# Ảnh Q7 cho Quốc Hiếu — 06/12/2026

Ảnh chụp thật từ máy Mac chạy container SQL Server Q7; dùng theo mã trong `docs/QLTTNN-Huong-Dan-Chup-Anh.md`.

| Ảnh | Nội dung |
|---|---|
| `E-3.1-01-Q7.png` | `zerotier-cli listnetworks`: trạng thái `OK`; Network ID, tên mạng, MAC và IP được ẩn trong phần hiển thị. |
| `E-3.3-00-Q7.png` | Container SQL Server `sql-q7` đang chạy trên Mac. |
| `E-3.3-01-Q7.png` | SQL Server 2022 `16.0.4325.4`, database `QLTTNN_Q7`, danh sách 29 bảng. |
| `E-3.7-01-Q7.png` | Query B: dòng dữ liệu LAB `Q1-HV-LAB07`, site Q7, trạng thái `dang_hoc`. |

Ảnh version/bảng và LAB được chụp từ kết quả truy vấn chỉ đọc bằng `sqlcmd` trong container. Không có mật khẩu hoặc credential trong ảnh.

## Ảnh bổ sung từ VS Code — 12/12/2026

| Ảnh | Nội dung |
|---|---|
| `E-3.3-01-Q7-VSCode-01.png` | Query A trên VS Code, kết nối `localhost,1433` / `QLTTNN_Q7`; kết quả xác nhận `sql-q7`, SQL Server `16.0.4325.4`, Developer Edition và các dòng đầu danh sách bảng. |
| `E-3.3-01-Q7-VSCode-02.png` | Ảnh VS Code thứ hai của cùng query; bảng kết quả vẫn đang ở phần đầu. |
| `E-3.3-01-Q7-VSCode-full.png` | Ảnh chụp hoàn chỉnh từ VS Code: truy vấn `sys.tables`, kết nối Q7 và đủ 29 dòng kết quả hiển thị. |
| `E-3.7-01-Q7-VSCode.png` | Query B chạy trong VS Code trên `QLTTNN_Q7`; kết quả `Q1-HV-LAB07`, cơ sở Q7, trạng thái `dang_hoc`. |

Ghi chú: hai ảnh VS Code đầu là ảnh chụp phần đầu; ảnh `VSCode-full` chụp sau đó hiển thị đủ 29 dòng và được dùng làm bằng chứng hoàn chỉnh. Ảnh Terminal phía trên cũng ghi nhận 29 bảng.

## Ảnh bổ sung từ Terminal — 12/12/2026

| Ảnh | Nội dung |
|---|---|
| `E-3.3-02-Q7-RESTORE-VERIFY.png` | Chạy lại `RESTORE VERIFYONLY ... WITH CHECKSUM` cho backup Q7 sau migration; kết quả `The backup set on file 1 is valid.` |
| `E-3.3-02-Q7-RESTORE-VERIFY-VSCode.png` | Ảnh VS Code chạy câu lệnh trên kết nối `localhost,1433` / `QLTTNN_Q7`; Messages xác nhận backup hợp lệ. |
