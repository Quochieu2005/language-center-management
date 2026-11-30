# Đối soát schema Q7 so với Q1 (30/11/2026)

Kết quả của `python db/tools/schema_diff.py --site Q7` (chỉ đọc). Đối tượng chỉ có ở authority hoặc của replication được loại khỏi tổng.

```text
[bang] thiếu ở Q7: 0 (+4 chỉ có ở authority, không tính)
[cot] thiếu ở Q7: 0 (+22 chỉ có ở authority, không tính)
[check] thiếu ở Q7: 1 (+2 chỉ có ở authority, không tính)
   - CK__TrangThaiKho__id__06ED0088
[khoa_ngoai] thiếu ở Q7: 0 (+1 chỉ có ở authority, không tính)
[chi_muc] thiếu ở Q7: 8 (+2 chỉ có ở authority, không tính)
   - IX_DongBoTaiKhoan_retry
   - PK__DatChoEm__05896FBED4575A85
   - PK__DongBoTa__EF8E4C461834EFAB
   - unc1MSpub_identity_range
   - unc1sysarticleupdates
   - unc1syssubscriptions
   - unc2syspublications
   - uncsystranschemas
[trigger] thiếu ở Q7: 0 (+1 chỉ có ở authority, không tính)
[sequence] thiếu ở Q7: 0
[thu_tuc] thiếu ở Q7: 0
Tổng đối tượng thiếu (không tính của authority và hệ thống replication): 9
```
