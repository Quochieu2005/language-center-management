# TC-DTX-01 — Chuyển cơ sở bằng 2PC giữa Q1 và TD thật (27/11/2026)

**Kết quả:** đạt trên **hai máy thật**: Q1 (`DESKTOP-CK4K90F`) và TD (`DESKTOP-N47BBPH`), nối bằng Linked Server `LS_TD` và **MS DTC giữa hai máy** (workgroup, xác thực `NoAuth`). Đây là bằng chứng 2PC giữa các máy thật đầu tiên; bản [trên hai instance cùng máy](../2026-11-27/README.md) vẫn là bằng chứng cho các ca lỗi khác (đích offline, lỗi ở nguồn sau khi đích đã ghi). Chưa có Q7. Kịch bản [real_dtx.py](../../scripts/real_dtx.py), kết quả [results.json](results.json).

## Cách chạy

Qua service chuyển cơ sở thật của source (`create_transfer_request`, `decide_transfer`, `execute_approved_transfer`) với `TRANSFER_2PC_LINKED_SERVERS_JSON={"Q1":{"TD":"LS_TD"}}`; dùng học viên LAB đã nạp ở Q1, chưa có đăng ký nên không có công nợ. Cần MS DTC cho phép giao dịch mạng ở cả hai máy, migration 50 ở cả hai site.

## Kết quả

| Ca | Kết quả |
|---|---|
| 1. Chuyển `Q1-HV-LAB06` Q1 → TD | Service trả `complete=true, mechanism=2PC`. Nguồn: hồ sơ `da_chuyen_di`, giao dịch `hoan_tat`, đủ sự kiện `xac_nhan_ho_so_dich`, `cap_nhat_ho_so_nguon`, `hoan_tat`. Đích: hồ sơ `dang_hoc`, sự kiện `tao_ho_so_dich` và `hoan_tat`, đúng một thông báo cho nhân viên đích |
| 2. Đích từ chối: TD có sẵn hồ sơ xung đột cho `Q1-HV-LAB07` | Giao dịch bị hủy với `AcademicConflict` ("Đã tồn tại hồ sơ khác tại cơ sở đích"); **Q1 không đổi một dòng nào**. Gỡ hồ sơ xung đột rồi chạy lại: thành công, `LAB07` ở TD `dang_hoc`, ở Q1 `da_chuyen_di` |

## Phát hiện trong lúc chạy: migration 42 chưa áp lên Q1 và TD

Lần chạy đầu bị hủy với lỗi `CK_ThongBao_doi_tuong`: ràng buộc thông báo ở **cả Q1 và TD** chưa cho phép nhóm nhận `site_staff` (migration `42_add_site_staff_notification_audience.sql` chưa chạy). Bước kích hoạt học viên ở đích ghi một thông báo `site_staff`, nên lỗi này ảnh hưởng **cả hai đường chuyển cơ sở**, không riêng 2PC. Đã áp migration 42 lên Q1 và TD rồi chạy lại. Trên database tạm không thấy lỗi vì ở đó có áp 42. Dòng sự kiện `that_bai` ở nguồn (giao dịch `Q1-CC-000001`) là dấu vết của lần hủy đầu; lịch sử chỉ thêm nên được giữ. Q7 cũng cần migration 42.

Điểm đáng ghi: ngay lần hủy đầu, **2PC hủy trọn vẹn**: hồ sơ ở Q1 vẫn nguyên và TD chưa có gì, dù lỗi xảy ra ở bước cuối ở phía TD.

## Cấu hình MS DTC đã dùng

Trên **cả hai máy**: `Set-DtcNetworkSetting -DtcName Local -InboundTransactionsEnabled $true -OutboundTransactionsEnabled $true -AuthenticationLevel NoAuth`, khởi động lại `MSDTC` và `MSSQLSERVER` (SQL Server chỉ nạp lại cấu hình DTC khi khởi động), bật nhóm luật firewall "Distributed Transaction Coordinator". Chi tiết ở [runbook](../../../QLTTNN-Chay-Bang-Chung-Site-That.md#2pc). Lỗi dọc đường: *"The transaction manager has disabled its support for remote/network transactions"* khi một máy chưa bật (lúc đầu lệnh được chạy nhầm sang máy khác).

## Giới hạn

- Hai máy Windows, hai site; chưa có Q7 (SQL Server Linux trong Docker, MS DTC cần cấu hình riêng).
- Chưa thử lỗi trước/sau commit trên máy thật (đích offline giữa chừng): các ca đó đã đạt trên [hai instance cùng máy](../2026-11-27/README.md).
- Chưa thử chuyển ngược TD → Q1 (cần Linked Server `LS_Q1` trên TD).
- Dữ liệu LAB (`Q1-HV-LAB06`, `Q1-HV-LAB07`) nay nằm ở TD và `da_chuyen_di` ở Q1; lịch sử chuyển cơ sở chỉ thêm nên không dọn được. Mã đều có nhãn `LAB`.
- Chưa kiểm tra qua HTTP và giao diện.
