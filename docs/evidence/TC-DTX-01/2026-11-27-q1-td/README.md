# TC-DTX-01 — Chuyển cơ sở bằng 2PC giữa Q1 và TD thật (27/11/2026)

**Kết quả:** đạt trên **hai máy thật**: Q1 (`DESKTOP-CK4K90F`) và TD (`DESKTOP-N47BBPH`), nối bằng Linked Server `LS_TD` và **MS DTC giữa hai máy** (workgroup, xác thực `NoAuth`). Đây là bằng chứng 2PC giữa các máy thật đầu tiên; bản [trên hai instance cùng máy](../2026-11-27/README.md) vẫn là bằng chứng cho các ca lỗi khác (đích offline, lỗi ở nguồn sau khi đích đã ghi). Chưa có Q7. Kịch bản [real_dtx.py](../../scripts/real_dtx.py), kết quả [results.json](results.json).

## Cách chạy

Qua service chuyển cơ sở thật của source (`create_transfer_request`, `decide_transfer`, `execute_approved_transfer`) với `TRANSFER_2PC_LINKED_SERVERS_JSON={"Q1":{"TD":"LS_TD"}}`; dùng học viên LAB đã nạp ở Q1, chưa có đăng ký nên không có công nợ. Cần MS DTC cho phép giao dịch mạng ở cả hai máy, migration 50 ở cả hai site.

## Kết quả

| Ca | Kết quả |
|---|---|
| 1. Chuyển `Q1-HV-LAB06` Q1 → TD | Service trả `complete=true, mechanism=2PC`. Nguồn: hồ sơ `da_chuyen_di`, giao dịch `hoan_tat`, đủ sự kiện `xac_nhan_ho_so_dich`, `cap_nhat_ho_so_nguon`, `hoan_tat`. Đích: hồ sơ `dang_hoc`, sự kiện `tao_ho_so_dich` và `hoan_tat`, đúng một thông báo cho nhân viên đích |
| 2. Đích từ chối: TD có sẵn hồ sơ xung đột cho `Q1-HV-LAB07` | Giao dịch bị hủy với `AcademicConflict` ("Đã tồn tại hồ sơ khác tại cơ sở đích"); **Q1 không đổi một dòng nào**. Gỡ hồ sơ xung đột rồi chạy lại: thành công, `LAB07` ở TD `dang_hoc`, ở Q1 `da_chuyen_di` |
| 3. Đích **mất kết nối** giữa chừng (mô phỏng từ phía Q1), học viên `Q1-HV-LAB09` | `LS_TD` tạm trỏ sang cổng đóng: chuyển cơ sở trả `AcademicInfrastructureUnavailable` (lỗi hạ tầng, giữ để thử lại), **Q1 vẫn `dang_hoc` và TD chưa có hồ sơ**, chỉ thêm sự kiện `that_bai` ở nguồn. Khôi phục `LS_TD` về địa chỉ thật rồi chạy lại: thành công, Q1 `da_chuyen_di`, TD `dang_hoc` ([offline.json](offline.json), kịch bản [real_dtx_offline.py](../../scripts/real_dtx_offline.py)) |

Ca 3 là **mô phỏng ở tầng Linked Server** (tạm xóa và tạo lại `LS_TD` trỏ sang cổng đóng, như máy TD tắt hoặc ZeroTier rớt khi Q1 gọi sang), không phải tắt dịch vụ SQL Server của TD; lúc chạy, TD vẫn đang hoạt động bình thường. Sau khi chạy, `LS_TD` đã khôi phục và thử lại bằng `BEGIN DISTRIBUTED TRANSACTION` cho kết quả đạt.

## Phát hiện trong lúc chạy: migration 42 chưa áp lên Q1 và TD

Lần chạy đầu bị hủy với lỗi `CK_ThongBao_doi_tuong`: ràng buộc thông báo ở **cả Q1 và TD** chưa cho phép nhóm nhận `site_staff` (migration `42_add_site_staff_notification_audience.sql` chưa chạy). Bước kích hoạt học viên ở đích ghi một thông báo `site_staff`, nên lỗi này ảnh hưởng **cả hai đường chuyển cơ sở**, không riêng 2PC. Đã áp migration 42 lên Q1 và TD rồi chạy lại. Trên database tạm không thấy lỗi vì ở đó có áp 42. Dòng sự kiện `that_bai` ở nguồn (giao dịch `Q1-CC-000001`) là dấu vết của lần hủy đầu; lịch sử chỉ thêm nên được giữ. Q7 cũng cần migration 42.

Điểm đáng ghi: ngay lần hủy đầu, **2PC hủy trọn vẹn**: hồ sơ ở Q1 vẫn nguyên và TD chưa có gì, dù lỗi xảy ra ở bước cuối ở phía TD.

## Cấu hình MS DTC đã dùng

Trên **cả hai máy**: `Set-DtcNetworkSetting -DtcName Local -InboundTransactionsEnabled $true -OutboundTransactionsEnabled $true -AuthenticationLevel NoAuth`, khởi động lại `MSDTC` và `MSSQLSERVER` (SQL Server chỉ nạp lại cấu hình DTC khi khởi động), bật nhóm luật firewall "Distributed Transaction Coordinator". Chi tiết ở [runbook](../../../QLTTNN-Chay-Bang-Chung-Site-That.md#2pc). Lỗi dọc đường: *"The transaction manager has disabled its support for remote/network transactions"* khi một máy chưa bật (lúc đầu lệnh được chạy nhầm sang máy khác).

## Chiều ngược TD → Q1 bằng 2PC: đạt, bằng chế độ "kéo" (Q1 điều phối)

Cách đầu (TD điều phối, gọi sang Q1 qua Linked Server `LS_Q1`) **không chạy được**: Q1 chỉ cho đăng nhập Windows nên phải bật chế độ hỗn hợp và tạo tài khoản SQL giới hạn, và dù đã làm đủ (tài khoản, quyền, `LS_Q1` kèm hai ánh xạ đăng nhập, cổng 1433 thông, cùng ProcessID giữa SSMS và ứng dụng) mọi lời gọi từ tài khoản ứng dụng của TD vẫn bị `7416: no login-mapping exists`. Chưa tìm ra nguyên nhân và không cần nữa, vì đã có cách không dùng `LS_Q1`.

**Chế độ "kéo":** site **đích** điều phối. Q1 mở giao dịch phân tán, gọi TD qua `LS_TD` (đã có và đã dùng cho chiều Q1 → TD) để làm phần "nguồn", rồi tự làm phần "đích" cục bộ, rồi commit. Hai thủ tục mới trong migration 50: `sp_chuyen_co_so_nguon_2pc` (phần nguồn, trả hồ sơ học viên qua tham số OUTPUT) và `sp_chuyen_co_so_2pc_tu_dich` (điều phối ở đích). Ứng dụng chọn chế độ này khi có `TRANSFER_2PC_PULL_LINKED_SERVERS_JSON` (đích → nguồn → Linked Server trên đích). Mỗi cặp site chỉ cần **một** Linked Server theo một chiều và không cần tài khoản SQL mới.

Kết quả trên máy thật ([results-pull.json](results-pull.json), kịch bản [real_dtx_pull.py](../../scripts/real_dtx_pull.py)), học viên `Q1-HV-LAB07` (đang ở TD):

| Ca | Kết quả |
|---|---|
| 1. Đích từ chối (hồ sơ cũ ở Q1 tạm đặt `dang_hoc`, lệnh luôn khôi phục) | `AcademicConflict`; **TD không đổi một dòng nào** và hồ sơ ở Q1 về lại `da_chuyen_di` |
| 2. Chuyển thành công TD → Q1 (nhánh quay lại cơ sở cũ) | `complete=true, mechanism=2PC`: TD `da_chuyen_di`, giao dịch `hoan_tat`; Q1 `dang_hoc`, đúng một thông báo cho nhân viên Q1 |

Trước đó, giao dịch `TD-CC-000001` (`Q1-HV-LAB06` quay về Q1) cũng được hoàn tất bằng đường phục hồi tiến (không 2PC) và đạt. Các dòng sự kiện `that_bai` ở TD là dấu vết các lần chạy 2PC thất bại trước đó (lịch sử chỉ thêm).

**Dọn dẹp bảo mật:** `dtx_link` đã gỡ khỏi Q1. Cần đưa Q1 về chế độ chỉ Windows (và khởi động lại SQL Server) và gỡ `LS_Q1` trên TD (`EXEC sp_dropserver 'LS_Q1','droplogins'`); chế độ kéo không dùng cả hai. Bài học: chế độ hỗn hợp trên Q1 cộng cổng 1433 mở trong ZeroTier làm tài khoản SQL thành bề mặt tấn công.

## Giới hạn

- Hai máy Windows, hai site; chưa có Q7 (SQL Server Linux trong Docker, MS DTC cần cấu hình riêng).
- Ca đích mất kết nối là mô phỏng ở tầng Linked Server; chưa tắt dịch vụ SQL Server của TD thật (cần chủ máy TD). Ca "lỗi ở nguồn sau khi đích đã ghi" đã đạt trên [hai instance cùng máy](../2026-11-27/README.md).
- Chiều ngược chạy bằng chế độ "kéo" (Q1 điều phối); chưa thử chế độ "kéo" khi TD (nguồn) mất kết nối thật giữa chừng.
- Dữ liệu LAB: `Q1-HV-LAB09` nằm ở TD (`dang_hoc`) và `da_chuyen_di` ở Q1; `Q1-HV-LAB06` và `Q1-HV-LAB07` đã quay về Q1 (`dang_hoc`, `da_chuyen_di` ở TD); lịch sử chuyển cơ sở chỉ thêm nên không dọn được. Mã đều có nhãn `LAB`.
- Chưa kiểm tra qua HTTP và giao diện.
