# TC-DQ-01 — Truy vấn phân tán khi cả ba site hoạt động (29/11/2026)

**Kết quả:** đạt. Đây là trạng thái **sau phục hồi** của chuỗi kiểm chứng: 27/11 mất hai site (Q7 và TD), 27/11 mất một site (Q7), 29/11 cả ba site lên. Chỉ đọc. Kịch bản [real_dq.py](../../scripts/real_dq.py); kết quả [results.json](results.json). (Bộ kiểm "mất site" trong kịch bản trả `verdict=false` vì lần này không có site mất; các trường dưới đây là điều cần xem.)

| Bước | Kết quả |
|---|---|
| Kết nối TCP | Q1, Q7, TD đều truy cập được |
| Đếm trực tiếp bằng SQL | Q1: 4, Q7: 0, TD: 107 học viên đang học |
| Global Query (0,3 giây) | `complete=true`, `missing_sites=[]`, tổng **111** khớp đúng tổng SQL trực tiếp |
| Truy vấn cục bộ từng site | Cả ba `complete=true` và đúng số của từng site |
| HTTP `GET /api/v1/courses/` | 200, `complete=true`, không thiếu site, không lệch |
| HTTP `GET /api/v1/blog/articles/` | 200, `complete=true`, không thiếu site, không lệch |

## Phát hiện: hệ thống tự báo bản Blog lệch ở Q7

Lần chạy đầu của ngày, ngay khi Q7 vừa lên, endpoint Blog báo `complete=false` với `inconsistent_sites=["Q7"]` (không phải `missing_sites`): Q7 truy cập được nhưng bản bài `bat-dau-hoc-ngoai-ngu` ở Q7 là bản cũ (nội dung ngắn hơn, thiếu ảnh bìa) so với Q1. Hệ thống phát hiện đúng và không che lệch. Đã đối soát bằng [blog_reconcile.py](../../../../db/tools/blog_reconcile.py) (chép bản của Q1 sang Q7, có dòng audit), rồi chạy lại: `complete=true`. Phát hiện này giống lệch Blog ở TD đã xử lý trước đó (bài do nhóm tạo lúc Q7 và TD chưa nhận bản mới).

## Giới hạn

- Chỉ đọc; chưa kiểm tra endpoint admin (cần đăng nhập).
- Số 107 ở TD là số tại thời điểm chạy (đã gồm các hồ sơ LAB đang `dang_hoc` ở TD tại lúc đó).
