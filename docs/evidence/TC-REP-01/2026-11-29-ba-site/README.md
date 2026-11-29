# TC-REP-01 — Đối chiếu bản sao danh mục trên cả ba site thật (29/11/2026)

**Kết quả:** các bảng nhân bản **khớp nhau trên cả ba site** (số dòng và checksum nội dung, bỏ `ngay_tao` và `cap_nhat_luc` là thời điểm ghi riêng từng site). Kịch bản [real_frag.py](../../scripts/real_frag.py) (dùng chung với TC-FRAG-01); kết quả [results.json](results.json).

| Bảng | Cơ chế | Q1 | Q7 | TD | Khớp |
|---|---|---|---|---|---|
| `CoSo` | SQL Server transactional replication | 3 | 3 | 3 | có |
| `MonHoc` | SQL Server transactional replication | 3 | 3 | 3 | có |
| `KhoaHoc` | cơ chế ứng dụng (`sync_khoa_hoc`) | 3 | 3 | 3 | có |
| `TaiKhoan` | trigger, hàng đợi, worker `sync_accounts` | 11 | 11 | 11 | có |

## Q7 được bù sau khi mở lại (đây là phần lan truyền sau khi site phục hồi)

- **`TaiKhoan`:** hàng đợi tới Q7 có 11 tài khoản chờ (Q7 chỉ có 7). Một lượt `sync_accounts` giao hết 11; hàng đợi về 0.
- **`KhoaHoc`:** Q7 chỉ có 2 khóa, Q1 và TD có 3. Có 3 thao tác chờ (tạo một khóa và hai lần sửa học phí do bài [sửa-rồi-lan-truyền](../2026-11-27-site-that/README.md)). Đã gặp một **lỗi thật** và đã sửa, xem dưới.
- **Blog:** bài và danh mục LAB (hàng đợi 4 mục) hoàn tất, xem [TC-SYNC-01](../../TC-SYNC-01/2026-11-27-site-that/README.md).

## Phát hiện: lỗi đối soát `KhoaHoc` khi hai lần sửa xếp hàng cho một site đang tắt

Khi worker phát lại 3 thao tác cho Q7, cả ba bị chuyển sang `can_doi_soat` ("ACK khóa học không khớp yêu cầu đang chờ"). Nguyên nhân: khi phát lại thao tác cũ (tạo khóa), worker so bản hiện tại ở site **đã ACK** (Q1, TD) với trạng thái ngay sau thao tác đó; nhưng hai lần sửa sau đó đã tăng `phien_ban` ở các site này, nên khác và bị coi là xung đột. Đây là đúng lớp lỗi từng gặp ở hàng đợi Blog (hai lần sửa khi một site tắt). Hệ quả thật: các thao tác `can_doi_soat` **chặn mọi thao tác ghi khóa học mới** cho đến khi đối soát tay.

Sửa: với site đã có ACK hợp lệ, chỉ cần ACK khớp yêu cầu, không so lại bản hiện tại (site có thể đã đi tiếp bằng các thao tác sau). Có test hồi quy `test_ack_site_that_moved_on_through_later_edits_is_not_a_conflict` (thất bại với bản cũ, đạt với bản mới). Sau khi sửa, ba thao tác kẹt được thử lại theo thứ tự cũ đến mới và hoàn tất; `KhoaHoc` giờ khớp ở cả ba site.

## Giới hạn

- Đối chiếu trạng thái tại một thời điểm, cộng các lần lan truyền đã làm ([27/11](../2026-11-27-site-that/README.md) cho Q1 và TD; Q7 qua worker như trên).
- Sửa `MonHoc` (qua Publication) trên ba site chưa thử, vì để lại dữ liệu thử trong danh mục dùng chung.
