# TC-DTX-01 — Chuyển TD → Q1 bằng 2PC, chạy lại (16/12/2026)

**Kết quả:** đạt. Học viên LAB `Q1-HV-LAB09` chuyển từ TD về Q1 bằng 2PC (MS DTC) ở chế độ "kéo": Q1 (site đích) điều phối qua Linked Server `LS_TD`. Đi đúng service của source: tạo đề nghị tại TD, Admin Big duyệt, Coordinator thực hiện. Kết quả đầy đủ: [results.json](results.json).

Chạy: `./src/api/.venv/Scripts/python.exe -X utf8 docs/evidence/scripts/real_dtx_pull_lab09.py` (cần Q1 và TD bật, MS DTC cho phép giao dịch mạng ở cả hai máy).

| | Trước | Sau |
|---|---|---|
| TD (nguồn) | `dang_hoc` | `da_chuyen_di`, giữ hồ sơ; giao dịch `hoan_tat`; 5 sự kiện append-only |
| Q1 (đích) | `da_chuyen_di` (hồ sơ cũ) | `dang_hoc`; 2 sự kiện; 1 thông báo cho nhân viên Q1 |

Trả về `complete=true`, `mechanism=2PC`. Mỗi site đúng 1 hồ sơ, không tạo bản trùng. Dashboard sau khi chuyển: đủ 3 site, tổng 111 (Q1 3 → 4, TD 106 → 105).

## Giới hạn

- Chỉ chiều TD → Q1 (nhánh quay lại cơ sở cũ), học viên LAB không có tài khoản nên chưa kiểm tra giữ `ma_tai_khoan` ở lần chạy này (đã có ở các lần chạy trước).
- Không thử lỗi trước/sau khi đích commit ở lần này (đã có ở [2026-11-27-q1-td](../2026-11-27-q1-td/README.md)).
- Thêm một chuyển cơ sở hoàn tất vào lịch sử `LAB09`; lịch sử append-only nên không xóa được.
- `ket_luan` trong results.json được tính lại từ dữ liệu đã đo sau khi bỏ một điều kiện thừa về tài khoản trong script; giao dịch không chạy lại.
- Q7 và TD từng mất kết nối vài phút trước lần chạy này rồi tự lên lại; chưa rõ nguyên nhân.
