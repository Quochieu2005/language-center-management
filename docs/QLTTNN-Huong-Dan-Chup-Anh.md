# Hướng dẫn chụp ảnh cho báo cáo (chia theo người)

Hạn nộp 17/12/2026. Đề nghị gửi đủ ảnh trước **06/12**. Mã ảnh khớp với [phụ lục A của báo cáo](QLTTNN-Bao-Cao-Ban-Nhap.md#phụ-lục-a-danh-sách-ảnh-và-bằng-chứng-cần-thu).

## Quy tắc chung

- Chụp cả cửa sổ, thấy được **tên máy/cơ sở**, lệnh đã chạy và kết quả.
- **Che trước khi gửi:** mật khẩu, token, địa chỉ IP, Network ID của ZeroTier, email thật.
- Đặt tên `<mã>-<site>.png` (ví dụ `E-3.4-01-Q1.png`), lưu vào `docs/evidence/ANH-BAO-CAO/` rồi gửi cho Quốc Hiếu.
- Chạy lỗi thì chụp cả lỗi và báo lại, đừng tự sửa dữ liệu.
- Trong SSMS, chọn đúng database của cơ sở trước khi chạy: `QLTTNN_Q1`, `QLTTNN_Q7`, `QLTTNN_TD_MOI`.

## Quốc Hiếu (máy Q1)

| Mã | Làm gì | Chụp gì |
|---|---|---|
| E-3.1-01 | PowerShell (quản trị): `zerotier-cli listnetworks` | Trạng thái `OK` (che Network ID và IP) |
| E-3.1-02 | Với từng máy: `Test-NetConnection <IP máy SQL> -Port 1433` | `TcpTestSucceeded : True` (che IP). Chạy khi cả ba máy đang bật |
| E-3.3-01 | Query A bên dưới | Phiên bản và danh sách bảng |
| E-3.4-01 | SSMS → SQL Server Agent → Jobs → chuột phải job replication → View History | Agent đang chạy và lịch sử job thành công |
| E-3.6-01 | SSMS → Replication → Local Publications (mở rộng thấy Subscription); chuột phải → Launch Replication Monitor | Publication, hai Subscription, trạng thái trong Monitor |

## Trần Vũ Minh Khôi (máy Q7)

| Mã | Làm gì | Chụp gì |
|---|---|---|
| E-3.1-01 | `sudo zerotier-cli listnetworks` | Trạng thái `OK` (che Network ID và IP) |
| E-3.3-01 | Query A trên `QLTTNN_Q7` | Phiên bản và danh sách bảng |
| E-3.7-01 | Query B trên `QLTTNN_Q7` | Dữ liệu LAB của Q7 |

## Nguyễn Minh Đức (máy TD)

| Mã | Làm gì | Chụp gì |
|---|---|---|
| E-3.1-01 | `zerotier-cli listnetworks` | Trạng thái `OK` (che Network ID và IP) |
| E-3.3-01 | Query A trên `QLTTNN_TD_MOI` | Phiên bản và danh sách bảng |
| E-3.7-01 | Query B trên `QLTTNN_TD_MOI` | Dữ liệu LAB của TD |
| E-3.3-02 | Lệnh C (tài khoản quản trị) | Dòng *"The backup set on file 1 is valid."* |

## Nguyễn Minh Tâm (tài khoản, dữ liệu dùng chung; ngồi cùng máy chạy web)

| Mã | Làm gì | Chụp gì |
|---|---|---|
| E-3.6-02 | Chạy Query D ở cả ba site (trước). Admin Big sửa mô tả một môn học trên web. Chạy lại Query D ở ba site (sau). Sửa mô tả về như cũ | 6 ảnh trước/sau, thấy `mo_ta` và `phien_ban` đổi giống nhau |
| E-3.7-06 | Đăng nhập lần lượt từng vai trò, thử một việc được phép và một việc **không** được phép (ví dụ Tư vấn thử cấp tài khoản) | Màn hình thành công và màn hình bị từ chối của mỗi vai trò |
| E-3.7-06 | Query E | Trigger chặn sửa nhật ký (báo lỗi là đúng) |

## Phạm Quốc Việt (truy vấn toàn cục, demo)

| Mã | Làm gì | Chụp gì |
|---|---|---|
| E-3.7-02 | Query F ở cả ba site | Mỗi site chỉ có `ma_co_so` của chính nó |
| E-3.7-04 | Mở Dashboard admin khi đủ ba site. Nhờ Minh Đức tắt TD, tải lại trang. Bật TD, tải lại | 3 ảnh: đủ site, cảnh báo thiếu TD, đủ lại |
| E-3.7-05 | Query G ở nguồn và đích cho một phiếu đã hoàn tất, ví dụ `Q1-CC-000004` (Q1 → TD) | Phiếu `hoan_tat`; nguồn `da_chuyen_di`, đích `dang_hoc` |
| E-3.7-03 | Cùng Quốc Hiếu chạy `docs/evidence/scripts/real_con.py` (đọc ghi chú đầu file trước; cần dữ liệu LAB) | Hai phiên tranh chỗ cuối, chỉ một phiên thắng |

## Ảnh các màn hình cài đặt (file yêu cầu của giảng viên đòi chụp từng màn hình)

Phần mềm đã cài rồi thì mở lại trình cài đặt hoặc cửa sổ cấu hình để chụp, **không bấm hoàn tất** để tránh thay đổi hệ thống đang chạy.

| Mã | Người | Chụp gì |
|---|---|---|
| E-3.1-00 | Quốc Hiếu | ZeroTier Central: mạng và danh sách thiết bị đã duyệt (che Network ID, IP) |
| E-3.3-00 | Minh Đức (Windows), Minh Khôi (Docker) | Các bước cài SQL Server: chọn tính năng, instance, chế độ xác thực; lệnh và container đang chạy trên Mac |
| E-3.5-00 | Quốc Hiếu | SSMS → Linked Servers → New Linked Server: từng trang, rồi bấm **Cancel** |
| E-3.6-00 | Quốc Hiếu | Properties của Distributor, Publication và Subscription (xem lại, không tạo mới) |

## Các lệnh

**A. Phiên bản và danh sách bảng**

```sql
SELECT @@SERVERNAME AS may, DB_NAME() AS db,
       SERVERPROPERTY('ProductVersion') AS phien_ban, SERVERPROPERTY('Edition') AS edition;
SELECT name FROM sys.tables WHERE is_ms_shipped = 0 ORDER BY name;
```

**B. Dữ liệu LAB**

```sql
SELECT ma_hoc_vien, ma_co_so, trang_thai FROM dbo.HocVien WHERE ma_hoc_vien LIKE '%LAB%' ORDER BY ma_hoc_vien;
```

**C. Kiểm chứng bản sao lưu TD**

```sql
RESTORE VERIFYONLY FROM DISK = N'C:\Program Files\Microsoft SQL Server\MSSQL16.MSSQLSERVER\MSSQL\Backup\QLTTNN_TD_MOI_before_migration_20261202_224338.bak' WITH CHECKSUM;
```

**D. Môn học**

```sql
SELECT @@SERVERNAME AS may, ma_mon, ten_mon, mo_ta, phien_ban FROM dbo.MonHoc ORDER BY ma_mon;
```

**E. Thử sửa nhật ký (luôn hủy, không để lại thay đổi)**

```sql
BEGIN TRANSACTION;
UPDATE TOP (1) dbo.Logs SET ket_qua = ket_qua;
IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
```

**F. Phân mảnh ngang**

```sql
SELECT 'HocVien' AS bang, ma_co_so, COUNT(*) AS so_dong FROM dbo.HocVien GROUP BY ma_co_so
UNION ALL SELECT 'LopHoc', ma_co_so, COUNT(*) FROM dbo.LopHoc GROUP BY ma_co_so;
```

**G. Chuyển cơ sở**

```sql
SELECT @@SERVERNAME AS may, ma_chuyen, trang_thai, buoc_cuoi FROM dbo.GiaoDichChuyenCoSo WHERE ma_chuyen = 'Q1-CC-000004';
SELECT ma_hoc_vien, ma_co_so, trang_thai FROM dbo.HocVien WHERE ma_hoc_vien = 'Q1-HV-LAB06';
SELECT site_ghi, su_kien FROM dbo.LichSuChuyenCoSo WHERE ma_chuyen = 'Q1-CC-000004' ORDER BY ma_su_kien;
```
