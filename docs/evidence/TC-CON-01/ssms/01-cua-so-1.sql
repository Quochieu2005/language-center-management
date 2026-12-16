-- CỬA SỔ 1 = người đăng ký thứ nhất. Mở New Query nối vào Q1. Bôi đen và chạy TỪNG KHỐI (F5).
USE QLTTNN_Q1;

-- ===== KHỐI A: chạy trước. KHÔNG commit, giữ khóa =====
BEGIN TRAN;
SELECT si_so_hien_tai AS dang_co, si_so_toi_da AS suc_chua
FROM dbo.LopHoc WITH (UPDLOCK, HOLDLOCK) WHERE ma_lop = N'Q1-LH-DEMO01';   -- khóa dòng lớp

DECLARE @n INT;
UPDATE dbo.LopHoc SET si_so_hien_tai = si_so_hien_tai + 1
WHERE ma_lop = N'Q1-LH-DEMO01' AND si_so_hien_tai < si_so_toi_da;          -- chỉ tăng nếu còn chỗ
SET @n = @@ROWCOUNT;
SELECT CASE WHEN @n = 1 THEN N'THÀNH CÔNG: đã giữ được chỗ cuối' ELSE N'TỪ CHỐI: lớp đã đủ sĩ số' END AS ket_qua_cua_so_1;
-- (dừng ở đây, chuyển sang cửa sổ 2 chạy khối A của nó)

-- ===== KHỐI B: chỉ làm khi cửa sổ 2 đã ĐỨNG CHỜ =====
-- Xóa hai dấu -- ở đầu dòng dưới, bôi đen ĐÚNG dòng đó rồi F5 (đừng bấm F5 khi chưa bôi đen, sẽ chạy cả file).
-- COMMIT;
