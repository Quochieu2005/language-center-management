# Cấu hình MS DTC cho Q7 (SQL Server Linux trong Docker) để chuyển cơ sở bằng 2PC

Dành cho chủ máy Q7 (máy Mac chạy container `sql-q7`). Mục tiêu: để Q1 (Windows) mở giao dịch phân tán qua Linked Server `LS_Q7` và Q7 tham gia. Căn cứ: [How to Configure MSDTC on Linux](https://learn.microsoft.com/en-us/sql/linux/configure/distributed-transactions?view=sql-server-ver17) của Microsoft. Trang đó **không** nói gì về Docker, nên phần Docker dưới đây là cách nhóm đề xuất, chưa kiểm chứng trên Q7.

**Hiện trạng (01/12/2026):** Q1 đã kiểm tra 2PC hai chiều qua `LS_Q7` thành công (xem [TC-DTX-01](evidence/TC-DTX-01/2026-11-29-q1-q7/README.md)). Q7 chạy SQL Server 2022 `16.0.4325.4`; container hiện có hostname ổn định `sql-q7`, volume `qlttnn_q7_data`, các cổng MSDTC qua cầu nối socat và ánh xạ tên Q1/TD. Lỗi `0x8004D02A` trước đó do hostname và lỗi chính tả tên Q1 đã được xử lý. Chưa thử ngắt Q7 thật để kiểm chứng cảnh báo site mất kết nối.

## Cách hoạt động, ngắn gọn

MSDTC trên Linux dùng hai cổng: **`network.rpcport`** (RPC endpoint mapper) và **`distributedtransaction.servertcpport`** (máy chủ MSDTC). Windows luôn gọi cổng **135** để hỏi "MSDTC ở cổng nào", nên cổng 135 phải được chuyển tới `rpcport` (13500); rồi Windows gọi tiếp cổng `servertcpport` (51999). Trong Docker, việc chuyển cổng làm bằng cách **publish cổng** ra máy Mac, không cần `iptables`.

## Các bước (trên máy Mac của Q7, terminal)

**0. Xem container và dữ liệu** (đừng bỏ qua, đây là bước tránh mất dữ liệu):
```bash
docker ps --format '{{.Names}}\t{{.Image}}\t{{.Ports}}'
CT=TEN-CONTAINER-SQL     # lấy từ lệnh trên
docker inspect $CT --format '{{json .Mounts}}'    # có volume cho /var/opt/mssql không?
```
Nếu `Mounts` rỗng thì dữ liệu nằm trong container: **không được xóa hoặc tạo lại container**; dùng cách B ở bước 2.

**1. Đặt cổng MSDTC và khởi động lại SQL Server trong container:**
```bash
docker exec -u 0 $CT /opt/mssql/bin/mssql-conf set network.rpcport 13500
docker exec -u 0 $CT /opt/mssql/bin/mssql-conf set distributedtransaction.servertcpport 51999
docker restart $CT
```
Các tham số RPC bảo mật (`allowonlysecurerpccalls`, `fallbacktounsecurerpcifnecessary`, `turnoffrpcsecurity`) để mặc định `0`: MSDTC trên Linux mặc định không xác thực RPC, khớp với phía Windows đang đặt `NoAuth`. Cấu hình ghi vào `/var/opt/mssql/mssql.conf` trong container, nên **mất nếu tạo lại container không có volume**.

**2. Mở cổng ra ngoài.** Chọn một cách:

- **Cách B (khuyên dùng, không đụng container SQL):** chạy một container "cầu nối" chuyển tiếp ba cổng:
  ```bash
  docker run -d --name q7-dtc-proxy --restart unless-stopped --link $CT:sqlq7 \
    -p 135:135 -p 13500:13500 -p 51999:51999 --entrypoint sh alpine/socat -c \
    "socat TCP-LISTEN:135,fork,reuseaddr TCP:sqlq7:13500 & socat TCP-LISTEN:13500,fork,reuseaddr TCP:sqlq7:13500 & socat TCP-LISTEN:51999,fork,reuseaddr TCP:sqlq7:51999 & wait"
  ```
  Cổng 135 của Mac chuyển vào 13500 của container, hai cổng còn lại chuyển nguyên. Nếu Docker báo cổng 135 bị chiếm hoặc không đủ quyền, đóng chương trình đang dùng cổng đó hoặc chạy với quyền phù hợp.
- **Cách A (chỉ khi `Mounts` ở bước 0 có volume giữ `/var/opt/mssql`):** tạo lại container với thêm `-p 135:13500 -p 13500:13500 -p 51999:51999` (giữ nguyên volume, biến môi trường và `-p 1433:1433`), và thêm `--add-host` như bước 3. Luôn đặt hostname ổn định `--hostname sql-q7`; nếu thiếu, Docker tự gán hostname theo ID container, có thể khiến tên server mà MSDTC quảng bá thay đổi sau khi tạo lại. Không tạo lại container đang có dữ liệu nếu chưa xác nhận volume và lưu đủ cấu hình hiện tại.

**3. Cho container biết tên các máy Windows** (MSDTC gọi ngược theo tên máy). Chạy sau **mỗi lần** container khởi động lại, vì `/etc/hosts` của container bị tạo lại:
```bash
docker exec -u 0 $CT sh -c "grep -q DESKTOP-CK4K90F /etc/hosts || echo '10.114.155.205 DESKTOP-CK4K90F' >> /etc/hosts"
docker exec -u 0 $CT sh -c "grep -q DESKTOP-N47BBPH /etc/hosts || echo '10.114.155.193 DESKTOP-N47BBPH' >> /etc/hosts"
```
(`10.114.155.205` là Q1 và `10.114.155.193` là TD trong ZeroTier.)

**4. Tường lửa macOS:** nếu macOS hỏi cho phép Docker nhận kết nối đến, chọn Allow. Kiểm tra cổng lắng nghe trong container: `docker exec $CT ss -ltnp | grep -E '13500|51999'` (MSDTC chỉ lắng nghe cổng `servertcpport` sau giao dịch phân tán đầu tiên, nên 51999 có thể chưa hiện).

## Việc ở máy Q1 (admin PowerShell, bạn hoặc chủ máy Q1)

Windows cần phân giải tên máy chủ của Q7 (`sql-q7`, tên hostname của container, đúng giá trị `@@SERVERNAME` của Q7). Thêm vào tệp hosts của Q1:
```powershell
hostname
Add-Content -Path C:\Windows\System32\drivers\etc\hosts -Value "10.114.155.74 sql-q7"
Test-NetConnection sql-q7 -Port 135
```
Dòng cuối phải ra `TcpTestSucceeded : True` sau khi bước 2 xong. `LS_Q7` trên Q1 đã bật `rpc out` (29/11/2026).

## Kiểm tra (phần của nhóm Q1, sau khi bước 1 đến 3 xong)

1. `BEGIN DISTRIBUTED TRANSACTION; SELECT TOP 1 1 FROM LS_Q7.QLTTNN_Q7.dbo.CoSo; COMMIT;` trên Q1 phải chạy được (hiện lỗi "No transaction is active").
2. Chạy TC-DTX-01 giữa Q1 và Q7: chuyển một học viên Q1 → Q7 (chế độ đẩy) rồi Q7 → Q1 (chế độ kéo, Q1 điều phối qua `LS_Q7`); kịch bản `docs/evidence/scripts/real_dtx_q7.py`.

## Kết quả thực tế (30/11/2026)

Q7 đã chạy 2PC với Q1 hai chiều ([bằng chứng](evidence/TC-DTX-01/2026-11-29-q1-q7/README.md)). Cấu hình cuối cùng khác một chút so với các bước trên: chủ máy Q7 tạo lại container **giữ nguyên volume** `qlttnn_q7_data` với biến môi trường `MSSQL_RPC_PORT=13500` và `MSSQL_DTC_TCP_PORT=51999` (thay cho `mssql-conf set`), cộng container cầu nối `q7-dtc-proxy`. Các lỗi đã gặp và cách nhận ra:

- **Cổng mở nhưng không ai trả lời:** gửi thử gói RPC (bind của endpoint mapper) vào cổng 135 và 13500; phải nhận `bind_ack`. Nhận 0 byte nghĩa là SQL Server chưa nghe ở cổng đó (cấu hình chưa hiệu lực).
- **`0x8004D02A` "unable to push the transaction":** thường liên quan **phân giải tên máy**. Lần tạo container trước chưa đặt hostname nên Docker gán ID ngẫu nhiên; cần dùng `--hostname sql-q7` để giữ tên ổn định mà Q1 phân giải. Container cũng phải phân giải đúng tên Q1 (`DESKTOP-CK4K90F`) và TD (`DESKTOP-N47BBPH`): lỗi gõ thiếu một chữ cái làm hỏng cả giao dịch. Cấu hình hiện tại đã dùng hostname ổn định và ánh xạ `--add-host`.
- Dùng giao dịch .NET (`System.Transactions`) để lấy thông báo lỗi chi tiết hơn câu "No transaction is active" của SQL Server.

## Nếu không chạy được

MSDTC trên Linux có giới hạn riêng (chỉ SQL Server standalone, không với Always On). Nếu sau các bước trên Q1 vẫn không enlist được vào Q7, ghi lại thông báo lỗi chính xác của SQL Server và dừng: chuyển cơ sở có Q7 vẫn chạy bằng đường phục hồi tiến về phía trước (đã đạt trên các site khác), và báo cáo nêu rõ rằng 2PC được chứng minh giữa Q1 và TD (Windows) và trên hai instance cùng máy.
