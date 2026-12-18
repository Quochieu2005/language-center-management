-- Chạy sau khi chụp xong (cả hai cửa sổ trên đã COMMIT): xóa lớp thử.
USE QLTTNN_Q1;
DELETE FROM dbo.LopHoc WHERE ma_lop = N'Q1-LH-DEMO01';
SELECT COUNT(*) AS con_lai FROM dbo.LopHoc WHERE ma_lop = N'Q1-LH-DEMO01';   -- phải bằng 0
