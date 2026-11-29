# TC-SYNC-01 — Sửa Blog trên Q1 thật khi Q7 và TD mất kết nối (27/11/2026)

**Kết quả:** đạt cả hai phần trên site thật: **mất kết nối** (27/11, trên Q1, Q7 và TD offline) và **phục hồi** (29/11, Q7 mở lại).

## Cách chạy

[real_sync.py](../../scripts/real_sync.py) gọi `write_blog` của source (không đổi source). Kết quả đầy đủ: [results.json](results.json). Không ghi host hay thông tin đăng nhập.

## Kết quả

| Bước | Kết quả |
|---|---|
| 1. Tạo danh mục `lab-ev` | Ghi vào Q1; `complete=false`, `missing_sites=["Q7","TD"]`; hàng đợi 1 mục |
| 2. Tạo bài nháp `lab-bai-ev` | Ghi vào Q1; hàng đợi 2 mục |
| 3 và 4. Sửa tiêu đề hai lần liên tiếp | Mỗi lần ghi vào Q1 và báo thiếu Q7, TD; hàng đợi 3 rồi 4 mục |
| 5. Đọc lại ở Q1 | Tiêu đề là bản sửa lần 2: Q1 vẫn làm việc bình thường khi hai site kia mất |
| 6 và 7. Chạy worker khi hai site vẫn mất | Không hoàn tất mục nào (`completed=0`); cả 4 mục **được giữ lại** trong hàng đợi, không mất, không vào diện cần đối soát (`review_count=0`) |

Ý nghĩa cho báo cáo: khi site khác mất kết nối, thao tác ghi không bị chặn và không bị mất; yêu cầu được xếp hàng ở site điều phối và thử lại, đúng mô hình đồng bộ lười (GV-03).

## Trạng thái dữ liệu để lại

Bài và danh mục mang nhãn LAB, bài ở trạng thái **nháp**. Được giữ có chủ ý làm đầu vào cho phần phục hồi; **đã dọn** sau khi phục hồi (xem dưới).

## Phục hồi (29/11/2026): đạt

Khi Q7 mở lại, một lượt `reconcile_pending_blog_writes` **hoàn tất cả 4 mục** (tạo danh mục, tạo bài, hai lần sửa) theo đúng thứ tự, hàng đợi Blog về **0**. Ba site Q1, TD, Q7 cùng có bài `lab-bai-ev` với tiêu đề của **lần sửa thứ hai**, đúng kết quả cuối mong đợi. Sau đó dọn bài LAB và danh mục LAB ở **cả ba site** qua đường ghi Blog (xóa bài trước, danh mục sau); ba site hết dữ liệu LAB, hàng đợi vẫn 0. Kịch bản [real_sync_recovery.py](../../scripts/real_sync_recovery.py), kết quả [phuc-hoi.json](phuc-hoi.json). Cùng lúc worker `sync_accounts` giao 11 tài khoản chờ cho Q7.

Điều này hoàn tất TC-SYNC-01 trên site thật: mất kết nối (27/11, hai site tắt) → hai lần sửa xếp hàng → site lên lại → hội tụ.

## Giới hạn

- `TaiKhoan` và `KhoaHoc` được kiểm riêng trong [TC-REP-01](../../TC-REP-01/2026-11-29-ba-site/README.md).
- Blog ở TD và Q7 từng lệch Q1 ở bài `bat-dau-hoc-ngoai-ngu` từ trước; đã đối soát bằng `blog_reconcile.py` (TD ngày 27/11, Q7 ngày 29/11). Bài LAB mới không phụ thuộc điều đó.
