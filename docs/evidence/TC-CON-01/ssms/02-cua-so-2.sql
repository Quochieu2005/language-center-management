-- CỬA SỔ 2 = người đăng ký thứ hai. Mở New Query khác, nối vào Q1.
-- Chạy KHỐI A ngay sau khi cửa sổ 1 đã chạy xong khối A. Cửa sổ này sẽ ĐỨNG CHỜ (vòng xoay "Executing...").
USE QLTTNN_Q1;

-- ===== KHỐI A =====
BEGIN TRAN;
SELECT si_so_hien_tai AS dang_co, si_so_toi_da AS suc_chua
FROM dbo.LopHoc WITH (UPDLOCK, HOLDLOCK) WHERE ma_lop = N'Q1-LH-DEMO01';   -- đứng chờ ở đây cho tới khi cửa sổ 1 COMMIT

DECLARE @n INT;
UPDATE dbo.LopHoc SET si_so_hien_tai = si_so_hien_tai + 1
WHERE ma_lop = N'Q1-LH-DEMO01' AND si_so_hien_tai < si_so_toi_da;
SET @n = @@ROWCOUNT;
SELECT CASE WHEN @n = 1 THEN N'THÀNH CÔNG: đã giữ được chỗ cuối' ELSE N'TỪ CHỐI: lớp đã đủ sĩ số' END AS ket_qua_cua_so_2;

-- ===== KHỐI B: chạy sau khi khối A đã có kết quả =====
-- Xóa hai dấu -- ở đầu hai dòng dưới, bôi đen hai dòng đó rồi F5.
-- COMMIT;
-- SELECT si_so_hien_tai AS dang_co, si_so_toi_da AS suc_chua FROM dbo.LopHoc WHERE ma_lop = N'Q1-LH-DEMO01';
