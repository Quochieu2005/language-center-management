# Kiểm chứng bản sao lưu — Q1, TD và Q7 (đến 30/11/2026)

**Kết quả:** bản sao lưu COPY_ONLY gần nhất của Q7 và các bản đã ghi nhận của Q1, TD đọc được và hợp lệ theo `RESTORE VERIFYONLY ... WITH CHECKSUM`.

| Site | File sao lưu | Kết quả |
|---|---|---|
| **TD** | `QLTTNN_TD_MOI_before_migration_20261127_201022.bak` | *The backup set on file 1 is valid.* |
| **TD** | `QLTTNN_TD_MOI_before_47_48_20261126_230028.bak` | *The backup set on file 1 is valid.* |
| **Q1** | `QLTTNN_Q1_before_db_fix_f6fd9c64….bak` (20/11) | VERIFYONLY đạt |
| **Q1** | `QLTTNN_Q1_before_db_fix_ef272d4f….bak` (20/11) | VERIFYONLY đạt |
| **Q7** | `QLTTNN_Q7_before_submission_20261130.bak` (30/11, sau migration) | *The backup set on file 1 is valid.* |

Các file TD nằm trong `C:\Program Files\Microsoft SQL Server\MSSQL16.MSSQLSERVER\MSSQL\Backup\` trên máy TD (`DESKTOP-N47BBPH`); do công cụ `db/tools/apply_migrations.py --backup` tạo trước khi áp migration.

## Ảnh

[td-restore-verifyonly.png](td-restore-verifyonly.png): màn hình SSMS trên máy TD chạy hai lệnh `RESTORE VERIFYONLY` và hai dòng *"The backup set on file 1 is valid."*, hoàn tất lúc 2026-11-29 20:02:59 (+07:00). Ảnh do chủ máy TD chụp.

[q7-version-and-backup-verify.png](../../Q7-MSDTC/2026-11-30/q7-version-and-backup-verify.png): ảnh chụp Terminal trên máy Mac Q7, cho thấy phiên bản SQL Server 2022 `16.0.4325.4` và kết quả verify backup ngày 29/11. Backup mới ngày 30/11 được tạo bằng `COPY_ONLY, CHECKSUM`; ảnh lần chạy `RESTORE VERIFYONLY ... WITH CHECKSUM` có cả [Terminal](../../ANH-BAO-CAO/E-3.3-02-Q7-RESTORE-VERIFY.png) và [VS Code trên kết nối Q7](../../ANH-BAO-CAO/E-3.3-02-Q7-RESTORE-VERIFY-VSCode.png).

## Vì sao phải chạy bằng tài khoản quản trị

Tài khoản ứng dụng ở TD là `db_owner` (đủ quyền `BACKUP DATABASE`) nhưng **không có quyền `CREATE DATABASE`**, mà SQL Server đòi quyền này cho `RESTORE VERIFYONLY`. Thử bằng tài khoản ứng dụng cho lỗi `CREATE DATABASE permission denied in database 'master'` rồi `VERIFY DATABASE is terminating abnormally`. Không cấp thêm quyền cho tài khoản ứng dụng; kiểm chứng chạy bằng tài khoản Windows quản trị. Q1 kiểm bằng tài khoản Windows quản trị của máy Q1.

## Giới hạn

- `RESTORE VERIFYONLY` chỉ chứng minh file đọc được và nhất quán, **chưa chứng minh khôi phục thành công**. Chưa thử khôi phục sang database tên khác (`RESTORE DATABASE ... WITH MOVE`).
- Bản sao lưu gần nhất của Q1 là ngày 20/11, trước các migration 42, 47, 48, 49, 50; nếu cần bản sát thời điểm nộp thì sao lưu lại bằng `apply_migrations.py ... --backup`.
- Backup Q7 mới nhất được tạo sau migration ngày 30/11; metadata xác nhận `COPY_ONLY` và `has_backup_checksums=1`, `RESTORE VERIFYONLY ... WITH CHECKSUM` đạt. File nằm trong `/var/opt/mssql/data/` của volume `qlttnn_q7_data`.

## Bổ sung 12/12/2026: bản TD ngày 02/12

Chủ máy TD chạy `RESTORE VERIFYONLY ... WITH CHECKSUM` cho `QLTTNN_TD_MOI_before_migration_20261202_224338.bak`: *"The backup set on file 1 is valid."*, hoàn tất 2026-12-12 21:26:20 (+07:00). Ảnh: [E-3.3-02-TD-RESTORE-VERIFY.png](../../ANH-BAO-CAO/E-3.3-02-TD-RESTORE-VERIFY.png). Vẫn chưa thử khôi phục thật.
