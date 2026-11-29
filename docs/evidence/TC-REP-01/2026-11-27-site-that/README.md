# TC-REP-01 — Đối chiếu bản sao danh mục giữa Q1 và TD thật (27/11/2026)

**Kết quả:** các bảng nhân bản **khớp nhau giữa Q1 và TD** sau khi chạy một lượt worker đồng bộ tài khoản. Chỉ đọc (trừ lượt worker nêu dưới). **Chưa có Q7** (offline). Kịch bản [real_frag.py](../../scripts/real_frag.py) (dùng chung với TC-FRAG-01); kết quả [results.json](results.json).

| Bảng | Cơ chế nhân bản | Q1 | TD | Khớp |
|---|---|---|---|---|
| `CoSo` | SQL Server transactional replication | 3 dòng | 3 dòng | có |
| `MonHoc` | SQL Server transactional replication | 3 dòng | 3 dòng | có (cùng checksum) |
| `KhoaHoc` | cơ chế ứng dụng (`sync_courses`) | 3 dòng | 3 dòng | có |
| `TaiKhoan` | trigger, hàng đợi `DongBoTaiKhoan`, worker `sync_accounts` | 11 dòng | 11 dòng | có |

So sánh: số dòng và checksum nội dung toàn bộ cột, **trừ** `ngay_tao` và `cap_nhat_luc` (thời điểm ghi của riêng từng site; bản sao được chèn lúc đồng bộ nên khác nhau theo thiết kế) và cột rowversion.

## Phát hiện: TD thiếu 3 tài khoản vì hàng đợi tồn đọng

Lần đối chiếu đầu thấy `TaiKhoan` ở TD chỉ có 8 dòng, Q1 có 11: thiếu 1 nhân viên và 2 giáo viên. Nguyên nhân là hàng đợi `DongBoTaiKhoan` còn 11 tài khoản chờ gửi tới TD (nhiều lần thử đã thất bại lúc TD tắt máy). Khi TD bật lại, mình chạy một lượt `sync_accounts` (cùng hàm worker): hàng đợi tới TD về 0 và TD đủ 11 tài khoản. **Hàng đợi tới Q7 vẫn còn 11 tài khoản** vì Q7 offline; đây chính là hành vi thiết kế (nhớ site thiếu và phát lại), và bản sao Q7 sẽ được bù khi Q7 lên.

## Giới hạn

- Chỉ đối chiếu trạng thái tại một thời điểm; chưa sửa một dòng rồi xem lan truyền tới TD (sửa `MonHoc` bị từ chối khi thiếu Q7; sửa `KhoaHoc` hay `TaiKhoan` để lại dữ liệu thử trên site thật nên chưa làm).
- Chưa thử dừng dịch vụ hoặc ngắt VPN thật giữa chừng.
- Chưa có Q7.
