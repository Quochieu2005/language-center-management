# Đối soát schema TD so với Q1 (30/11/2026)

Kết quả của `python db/tools/schema_diff.py --site TD` (chỉ đọc). Đối tượng chỉ có ở authority hoặc của replication được loại khỏi tổng.

```text
[bang] thiếu ở TD: 0 (+4 chỉ có ở authority, không tính)
[cot] thiếu ở TD: 1 (+22 chỉ có ở authority, không tính)
   - YeuCauThanhToan.thanh_toan_luc_utc
[check] thiếu ở TD: 1 (+2 chỉ có ở authority, không tính)
   - CK__TrangThaiKho__id__06ED0088
[khoa_ngoai] thiếu ở TD: 0 (+1 chỉ có ở authority, không tính)
[chi_muc] thiếu ở TD: 11 (+2 chỉ có ở authority, không tính)
   - IX_DongBoTaiKhoan_retry
   - IX_YeuCauThanhToan_het_han
   - PK__DatChoEm__05896FBED4575A85
   - PK__DongBoTa__EF8E4C461834EFAB
   - UX_PhieuThu_ma_yeu_cau
   - UX_YeuCauThanhToan_mot_yeu_cau_mo
   - unc1MSpub_identity_range
   - unc1sysarticleupdates
   - unc1syssubscriptions
   - unc2syspublications
   - uncsystranschemas
[trigger] thiếu ở TD: 1 (+1 chỉ có ở authority, không tính)
   - TR_SuKienThanhToan_AppendOnly
[sequence] thiếu ở TD: 0
[thu_tuc] thiếu ở TD: 0
Tổng đối tượng thiếu (không tính của authority và hệ thống replication): 14
```
