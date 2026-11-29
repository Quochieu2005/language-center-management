# TC-FRAG-01 — Phân mảnh ngang trên cả ba site thật (29/11/2026)

**Kết quả:** đạt trên **Q1, Q7 và TD thật**. Chỉ đọc, cộng thử âm tính luôn bị hủy. Kịch bản [real_frag.py](../../scripts/real_frag.py); kết quả [results.json](results.json).

| Kiểm tra | Q1 | Q7 | TD |
|---|---|---|---|
| Ràng buộc `CK_*_site_local` bật và tin cậy | 17/17 | 17/17 | 17/17 |
| Dòng sai site (học viên, lớp, giáo viên, phòng, đăng ký) | 0 | 0 | 0 |
| Mảnh dẫn xuất mồ côi | 0 | 0 | 0 |
| Lớp còn mở lệch sĩ số | 0 | 0 | 0 |
| Học viên hiện hành / lớp / đăng ký | 4 / 0 / 0 | 0 / 0 / 0 | 121 / 35 / 190 |

**Mã không trùng giữa ba site và gộp đúng:** học viên hiện hành 125, lớp 35, giáo viên 28, phòng 28 (không mã nào xuất hiện ở hai site). **Thử âm tính:** 9 ca (3 loại ghi sai site × 3 site) đều bị đúng ràng buộc chặn (`CK_HocVien_site_local`, `CK_PhongHoc_site_local`, `CK_DangKy_site_local`) và đã ROLLBACK.

Sau chuyển cơ sở, site nguồn giữ một **bản lịch sử** `da_chuyen_di` (Q1: 1, TD: 2); đó là thiết kế (lịch sử chỉ thêm). Phép kiểm "mã không trùng" chỉ tính bản hiện hành: mỗi học viên có đúng một bản hiện hành, và Global Query không đếm bản lịch sử.

## Giới hạn

- Q7 chưa có học viên, lớp hay đăng ký hiện hành nên phần dẫn xuất ở Q7 là rỗng; phần có dữ liệu thật nằm ở TD.
- Chưa có bước tái thiết bằng UNION qua Linked Server; việc gộp làm ở tầng ứng dụng (đúng thiết kế không có kho trung tâm).
