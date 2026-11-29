# TC-FRAG-01 — Phân mảnh ngang trên Q1 và TD thật (27/11/2026)

**Kết quả:** đạt trên **hai site thật** (Q1 và TD, SQL Server 16.0.1000.6 ở cả hai). Chỉ đọc, cộng thử âm tính luôn bị hủy (không để lại dòng nào). **Chưa có Q7** (offline). Kịch bản [real_frag.py](../../scripts/real_frag.py); kết quả đầy đủ [results.json](results.json). Không in dữ liệu cá nhân.

## Kết quả

| Kiểm tra | Q1 | TD |
|---|---|---|
| Ràng buộc `CK_*_site_local` còn bật và tin cậy | 17/17 | 17/17 |
| Dòng sai site (`ma_co_so` khác site) ở học viên, lớp, giáo viên, phòng, đăng ký | 0 | 0 |
| Mảnh dẫn xuất mồ côi (đăng ký không có lớp hoặc học viên cùng site, buổi học không có lớp) | 0 | 0 |
| Lớp còn mở có sĩ số lưu khác số đăng ký còn hiệu lực | 0 | 0 |
| Quy mô | 2 học viên, chưa có lớp | 120 học viên, 35 lớp, 190 đăng ký |

**Tái thiết và rời nhau:** mã học viên, lớp, giáo viên, phòng **không trùng giữa hai site**; tổng các mảnh bằng tổng đếm từng site (122 học viên, 35 lớp, 28 giáo viên, 27 phòng).

**Thử âm tính** (mỗi site, một thao tác ghi sai site; tất cả bị từ chối và đã ROLLBACK):

| Thao tác | Bị từ chối bởi |
|---|---|
| Học viên có `ma_co_so` của site khác | `CK_HocVien_site_local` (ở cả Q1 và TD) |
| Phòng học có `ma_co_so` của site khác | `CK_PhongHoc_site_local` (ở cả Q1 và TD) |
| Đăng ký có `ma_co_so` của site khác | `CK_DangKy_site_local` (ở cả Q1 và TD) |

## Lưu ý về sĩ số lớp đã kết thúc

Bản chạy đầu báo 7 lớp ở TD có sĩ số lưu khác số đăng ký còn hiệu lực. Đó là **lớp đã kết thúc** (`ket_thuc`): đăng ký chuyển sang `hoan_thanh` còn sĩ số giữ nguyên số người đã học, đúng thiết kế. Kịch bản đã chia hai quy tắc: lớp còn mở so với đăng ký còn hiệu lực, lớp đã kết thúc so với đăng ký không bị huỷ. Cả hai đều bằng 0 sai lệch.

## Giới hạn

- Chỉ hai site; Q7 chưa đọc được. Q1 hiện hầu như chưa có lớp và đăng ký, nên phần mảnh dẫn xuất được kiểm trên dữ liệu của TD.
- Chưa có bước "tái thiết bảng toàn cục" bằng truy vấn UNION qua Linked Server; việc tái thiết ở đây là gộp kết quả ở tầng ứng dụng (đúng thiết kế không có kho trung tâm).
