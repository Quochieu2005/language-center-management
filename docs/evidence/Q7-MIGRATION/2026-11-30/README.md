# Q7 sau khi bổ sung migration — đối soát schema (29 và 30/11/2026)

**Kết quả:** Q7 (SQL Server 2022 `16.0.4325.4`, Developer, Linux trong Docker, instance `sql-q7`) đã đủ schema so với Q1. Trước đó Q7 mới có khoảng migration 27 và một phần 28 đến 39: dùng [schema_diff.py](../../../../db/tools/schema_diff.py) đo ra **khoảng 78 đối tượng thiếu** (bảng thanh toán SePay, cột đăng nhập Google/Facebook, ràng buộc hoàn tiền, ràng buộc thông báo `site_staff`, ảnh bìa Blog, thủ tục 2PC...). Chủ máy Q7 chạy `42 47 48 50` và phần còn lại bằng tài khoản quản trị (tài khoản ứng dụng của Q7 không có quyền ALTER, CREATE hay BACKUP).

| Kiểm tra | Kết quả |
|---|---|
| [schema-diff-Q7.md](schema-diff-Q7.md) | Còn 9 mục, **toàn là đối tượng chỉ có ở authority** (hàng đợi tài khoản, khóa email) hoặc **của replication** (`unc1MSpub...`, `sysarticleupdates`...). Không thiếu bảng, cột, khóa ngoại, trigger, sequence hay thủ tục nào |
| Migration 48 (vai trò `nguoi_dung`) | Công cụ không đọc được định nghĩa ràng buộc bằng tài khoản ứng dụng, nên kiểm bằng **hành vi**: chèn thử một tài khoản `nguoi_dung` trong giao dịch rồi hủy: Q1 và Q7 đều **chấp nhận**, không để lại dòng nào |
| Quyền thực thi thủ tục 2PC | Tài khoản ứng dụng của Q7 có `EXECUTE` trên cả bốn thủ tục |
| Dữ liệu dùng chung | `CoSo`, `MonHoc`, `KhoaHoc`, `TaiKhoan` khớp Q1 và TD sau khi worker bù (xem [TC-REP-01](../../TC-REP-01/2026-11-29-ba-site/README.md)) |
| Hàng đợi | Blog 4 mục và 11 tài khoản đã giao hết (xem [TC-SYNC-01](../../TC-SYNC-01/2026-11-27-site-that/README.md)) |

Các kiểm chứng trên Q7: TC-CON-01, TC-FRAG-01, TC-REP-01, TC-DQ-01 và TC-SYNC-01 (phục hồi) đạt; 2PC với Q1 hai chiều đạt ([TC-DTX-01](../../TC-DTX-01/2026-11-29-q1-q7/README.md)).

## Phát hiện phụ: TD còn thiếu vài đối tượng của migration SePay

Chạy cùng công cụ cho TD ([schema-diff-TD.md](schema-diff-TD.md)) cho thấy TD **còn thiếu** so với Q1 và Q7: cột `YeuCauThanhToan.thanh_toan_luc_utc`, chỉ mục `IX_YeuCauThanhToan_het_han`, `UX_PhieuThu_ma_yeu_cau` và `UX_YeuCauThanhToan_mot_yeu_cau_mo` (ràng buộc một yêu cầu thanh toán mở cho mỗi đợt), và trigger `TR_SuKienThanhToan_AppendOnly` (bảo vệ nhật ký sự kiện thanh toán chỉ-thêm). Các bảng thanh toán có ở TD nhưng dường như từ một bản cũ hơn của migration `31_add_sepay_tuition_payments.sql`. **Chưa sửa**: cần áp lại migration này cho TD (chạy lặp lại an toàn) sau khi có sự đồng ý; các mục còn thiếu liên quan SePay, tính năng chưa được kiểm chứng bằng giao dịch thật.

## Giới hạn

- `schema_diff` so theo tên đối tượng, không so định nghĩa chi tiết; tài khoản ứng dụng chỉ thấy đối tượng nó có quyền.
- Q7 có backup sau migration ngày 30/11: `QLTTNN_Q7_before_submission_20261130.bak`, tạo với `COPY_ONLY, CHECKSUM`; metadata trong `msdb` xác nhận cả hai cờ và lần chạy lại `RESTORE VERIFYONLY ... WITH CHECKSUM` trả `The backup set on file 1 is valid.`. Kết quả được ghi trong [BACKUP-VERIFY](../../BACKUP-VERIFY/2026-11-29/README.md), ảnh [Terminal](../../ANH-BAO-CAO/E-3.3-02-Q7-RESTORE-VERIFY.png) và [VS Code](../../ANH-BAO-CAO/E-3.3-02-Q7-RESTORE-VERIFY-VSCode.png).

**Đã sửa ngày 02/12/2026.** Chạy lại riêng migration 31 chưa đủ: cột `thanh_toan_luc_utc` chỉ nằm trong `CREATE TABLE` nên bị bỏ qua khi bảng đã có. Đã thêm lệnh bổ sung cột vào [31_add_sepay_tuition_payments.sql](../../../../db/31_add_sepay_tuition_payments.sql), rồi áp cho TD bằng `apply_migrations.py --apply --backup`. Sau đó `schema_diff.py --site TD` còn 9 mục (đối tượng chỉ có ở authority hoặc của replication), không còn thiếu cột hay trigger; ba chỉ mục SePay đã có và trigger đang bật. Bản sao lưu trước khi áp: `QLTTNN_TD_MOI_before_migration_20261202_224338.bak` (`COPY_ONLY`, `CHECKSUM`; chưa chạy `RESTORE VERIFYONLY`). `schema-diff-TD.md` là ảnh chụp trạng thái **trước** khi sửa.

## Ảnh liên quan (thư mục [Q7-MSDTC/2026-11-30](../../Q7-MSDTC/2026-11-30/))

- Ảnh SSMS thật trên máy Q1 (chủ máy chụp 30/11/2026): `ssms-ls-q7-properties-general.png`, `ssms-ls-q7-properties-security.png` (mật khẩu đã che), `ssms-q7-distributed-transaction.png` (`BEGIN DISTRIBUTED TRANSACTION` qua `LS_Q7` thành công).
- **Kết quả lệnh được ghi lại, không phải ảnh chụp màn hình**: `ls-q7-cau-hinh-va-doc.png`, `ls-q7-giao-dich-phan-tan.png`, `schema-diff-q7-terminal.png`, sinh bởi [q7_command_evidence.py](../../scripts/q7_command_evidence.py) và [render_command_evidence.py](../../scripts/render_command_evidence.py) từ [command-output.json](../../Q7-MSDTC/2026-11-30/command-output.json) (địa chỉ máy đã che). Mỗi ảnh có dải ghi chú ở đầu để không ghi nhầm là ảnh SSMS/Terminal.
