-- CỬA SỔ 3 (tùy chọn, để chụp ảnh): chạy khi cửa sổ 2 đang đứng chờ, sẽ thấy phiên nào bị phiên nào chặn.
USE QLTTNN_Q1;
SELECT r.session_id AS phien_dang_cho, r.blocking_session_id AS bi_chan_boi_phien, r.wait_type AS loai_cho,
       r.wait_time / 1000.0 AS da_cho_giay, SUBSTRING(t.text, 1, 90) AS lenh
FROM sys.dm_exec_requests r CROSS APPLY sys.dm_exec_sql_text(r.sql_handle) t
WHERE r.blocking_session_id <> 0;
