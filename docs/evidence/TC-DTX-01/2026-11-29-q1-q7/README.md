# TC-DTX-01 — Chuyển cơ sở bằng 2PC giữa Q1 (Windows) và Q7 (SQL Server Linux trong Docker) (29 và 30/11/2026)

**Kết quả:** đạt trên **hai máy thật khác hệ điều hành**: Q1 (Windows, MS DTC) và Q7 (SQL Server 2022 trên Linux trong Docker, MS DTC của Linux), nối bằng Linked Server `LS_Q7` qua ZeroTier. Đây là lần 2PC giữa Windows và Linux. Kịch bản [real_dtx_q7.py](../../scripts/real_dtx_q7.py) và [real_dtx_q7_conflict.py](../../scripts/real_dtx_q7_conflict.py); kết quả [results.json](results.json), [conflict.json](conflict.json). Cấu hình MS DTC của Q7: [QLTTNN-Q7-MSDTC-Linux.md](../../../QLTTNN-Q7-MSDTC-Linux.md).

## Kết quả (học viên LAB `Q1-HV-LAB07`)

| Ca | Kết quả |
|---|---|
| Phép thử DTC đơn giản | `BEGIN DISTRIBUTED TRANSACTION` qua `LS_Q7` và giao dịch .NET (`System.Transactions`) bao cả Q1 lẫn Q7: đạt |
| 1. Chiều đẩy, Q1 điều phối: Q1 → Q7 | `complete=true, mechanism=2PC`. Q1 `da_chuyen_di`, giao dịch `hoan_tat`, đủ sự kiện. Q7 hồ sơ `dang_hoc`, sự kiện `tao_ho_so_dich` và `hoan_tat`, đúng một thông báo |
| 2. Chiều kéo, Q1 điều phối qua `LS_Q7`: Q7 → Q1 (quay lại cơ sở cũ) | `complete=true, mechanism=2PC`. Q7 `da_chuyen_di`, giao dịch `hoan_tat`. Q1 `dang_hoc`, đúng một thông báo |
| 3. Q7 từ chối (hồ sơ ở Q7 tạm đặt `dang_hoc`, luôn khôi phục) | `AcademicConflict`; **Q1 không đổi dòng nào**, hồ sơ Q7 về lại `da_chuyen_di`. Sau đó chạy lại: thành công |

## Đường phục hồi tiến cũng chạy với Q7 (phương án dự phòng)

Khi **không** dùng 2PC (không đặt `TRANSFER_2PC_*`), chuyển cơ sở giữa Q1 và Q7 chạy theo đường phục hồi tiến: từng bước là transaction cục bộ ở từng site. Kết quả ([phuc-hoi-tien.json](phuc-hoi-tien.json), kịch bản [real_dtx_q7_rollforward.py](../../scripts/real_dtx_q7_rollforward.py)), học viên `Q1-HV-LAB07`:

| Chiều | Kết quả |
|---|---|
| Q7 → Q1 | `complete=true` (không có `mechanism`, tức không phải 2PC); Q7 `da_chuyen_di`, Q1 `dang_hoc` (nhánh quay lại cơ sở cũ), đúng một thông báo ở Q1, đủ sự kiện |
| Q1 → Q7 | `complete=true`; Q1 `da_chuyen_di`, Q7 `dang_hoc`, đúng một thông báo ở Q7 |

Vậy Q7 có **cả hai đường**: 2PC (cần MS DTC cấu hình đúng) và phục hồi tiến (chịu được site mất kết nối, không cần MS DTC). Trạng thái cuối của `Q1-HV-LAB07`: `dang_hoc` ở Q7, `da_chuyen_di` ở Q1.

## Hành trình chẩn đoán (để làm lại được và để báo cáo nói đúng)

Lỗi lúc đầu: `BEGIN DISTRIBUTED TRANSACTION` qua `LS_Q7` báo *"No transaction is active"* (SQL), còn giao dịch .NET báo rõ hơn: *"The MSDTC transaction manager was unable to push the transaction to the destination transaction manager..."* (`0x8004D02A`). Các nguyên nhân đã gặp, theo thứ tự:

1. **Q7 chưa có MS DTC:** cổng 135, 13500, 51999 đều bị từ chối. Sửa bằng cách đặt `network.rpcport` và `distributedtransaction.servertcpport`, rồi mở cổng ra ngoài bằng container cầu nối `socat` (chuyển 135 vào 13500).
2. **Cấu hình chưa có hiệu lực trong container:** cổng mở nhưng gói RPC thử gửi vào 135 và 13500 không được trả lời (kết nối đóng ngay) vì SQL Server chưa nghe ở 13500. Chủ máy Q7 tạo lại container **giữ nguyên volume dữ liệu** với biến môi trường `MSSQL_RPC_PORT=13500` và `MSSQL_DTC_TCP_PORT=51999`; sau đó cả ba cổng 135, 13500, 51999 trả `bind_ack`.
3. **Tên máy:** sau khi tạo lại, hostname của container thành mã ngẫu nhiên (`8e188293da7e`) khác `@@SERVERNAME` (`sql-q7`); MS DTC nhận diện máy bằng hostname. Thêm tên mới vào hosts của Q1.
4. **Nguyên nhân cuối: lỗi gõ tên Q1 trong `/etc/hosts` của container (thiếu chữ F)**, nên Q7 không gọi ngược được Q1. Mạng thì đo được là thông (Q1 mở nhiều kết nối tới cổng 51999 của Q7), nhưng MS DTC không hoàn tất bắt tay. Chủ máy Q7 tìm ra và thêm tên đúng; sau đó giao dịch chạy được.

Bài học: khi MS DTC Windows–Linux lỗi mà cổng đã thông, kiểm tra **phân giải tên theo cả hai chiều** (Windows → hostname của container, và container → tên máy Windows), và dùng `System.Transactions` để có thông báo lỗi chi tiết hơn SQL Server.

## Giới hạn

- Container Q7 ban đầu dùng hostname ngẫu nhiên (`8e188293da7e`); ngày 1/12/2026 đã tạo lại với `--hostname sql-q7`, giữ volume `qlttnn_q7_data`. `@@SERVERNAME` và `SERVERPROPERTY('MachineName')` hiện cùng là `sql-q7`.
- Tên Q1 và TD hiện được khai báo bằng `--add-host` khi tạo container; nếu tạo lại container, phải giữ hai ánh xạ này cùng hostname ổn định.
- Chưa thử ngắt Q7 giữa lúc Global Query đang chạy; cần phối hợp người theo dõi API để ghi nhận cảnh báo site thiếu và xác nhận phục hồi. Chưa thử 2PC giữa Q7 và TD.
- Dữ liệu LAB: sau năm lần chuyển (ba bằng 2PC, hai bằng phục hồi tiến), `Q1-HV-LAB07` cuối cùng `dang_hoc` ở **Q7** và `da_chuyen_di` ở Q1; lịch sử chuyển cơ sở chỉ thêm nên không dọn được. Mã có nhãn `LAB`.
