# TC-CON-01 — Tranh chỗ cuối trên Q7 thật (29/11/2026)

**Kết quả:** đạt trên **Q7 thật** (`QLTTNN_Q7`, SQL Server 2022 trên Linux trong Docker, instance `sql-q7`). Cùng cách chạy và cùng ba ca với bản [Q1](../2026-11-27-site-that/README.md) và [TD](../2026-11-27-site-td/README.md): `python docs/evidence/scripts/real_con.py Q7 2026-11-29-site-q7` sau khi nạp dữ liệu LAB. Chỉ ghi dữ liệu mang nhãn `LAB`, **đã dọn** sau khi chạy. Kết quả đầy đủ: [results.json](results.json).

| Ca | Kết quả |
|---|---|
| A. Chồng lấn: lớp `Q7-LH-LAB03` còn 1 chỗ, phiên 1 giữ khóa 2 giây, phiên 2 bắt đầu sau 0,5 giây | Phiên 1 thành công (2,42 giây); phiên 2 **phải chờ** (2,0 giây) rồi bị từ chối `ClassConflict`. Cuối: sĩ số 1, 1 đăng ký, 1 dòng học phí |
| B. 10 vòng, mỗi vòng một lớp 1 chỗ mới và một cặp học viên mới | Cả 10 vòng có đúng một thành công và một từ chối; không vượt sức chứa; sĩ số, đăng ký và học phí khớp |
| C. Lớp 5 chỗ, 12 phiên cùng lúc | 5 thành công, 7 từ chối; cuối: sĩ số 5, 5 đăng ký, 5 dòng học phí |

Với Q1, TD và Q7 cùng đạt, TC-CON-01 đã có bằng chứng trên **cả ba site**.

## Giới hạn

- Các phiên là luồng trong một tiến trình, kết nối qua mạng tới Q7; chưa nhiều máy hay nhiều tiến trình API.
- Ca A chèn `sleep` ở phía bộ kiểm thử để buộc chồng lấn; ca B và C dùng `Barrier`.
- Chưa kiểm tra qua HTTP hay trình duyệt.
