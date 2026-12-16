-- CỬA SỔ 0 (chạy một lần, trước khi demo): tạo lớp thử chỉ còn 1 chỗ trên Q1.
-- Mượn khóa học, giáo viên, phòng của một lớp có sẵn để thỏa ràng buộc.
USE QLTTNN_Q1;
GO
DECLARE @khoa NVARCHAR(40), @gv NVARCHAR(40), @phong NVARCHAR(40);
SELECT TOP 1 @khoa = ma_khoa_hoc, @gv = ma_giao_vien, @phong = ma_phong
FROM dbo.LopHoc WHERE trang_thai IN ('sap_mo', 'dang_hoc') ORDER BY ma_lop;

INSERT dbo.LopHoc (ma_lop, ma_co_so, ma_khoa_hoc, ma_giao_vien, ma_phong, ten_lop, si_so_toi_da, si_so_hien_tai,
                   ngay_khai_giang, ngay_ket_thuc, lich_hoc, gio_bat_dau, gio_ket_thuc, trang_thai)
VALUES (N'Q1-LH-DEMO01', 'Q1', @khoa, @gv, @phong, N'Lớp thử SSMS (1 chỗ)', 1, 0,
        DATEADD(DAY, 7, CONVERT(date, SYSUTCDATETIME())), DATEADD(DAY, 97, CONVERT(date, SYSUTCDATETIME())),
        N'T2-T4', '18:00', '20:00', 'sap_mo');

SELECT ma_lop, si_so_toi_da AS suc_chua, si_so_hien_tai AS dang_co FROM dbo.LopHoc WHERE ma_lop = N'Q1-LH-DEMO01';
