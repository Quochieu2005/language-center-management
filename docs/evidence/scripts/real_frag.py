"""TC-FRAG-01 và phần đối chiếu bản sao của TC-REP-01 trên các site THẬT đang truy cập được (không ghi dữ liệu).

- Phân mảnh ngang: mỗi site chỉ chứa dòng của chính nó (ma_co_so khớp), mảnh dẫn xuất không mồ côi, mã không trùng giữa các site,
  tổng các mảnh khớp tổng đếm từng site, 17 ràng buộc site-local còn bật và tin cậy.
- Thử âm tính: thao tác ghi sai site bị ràng buộc từ chối; mỗi thử nằm trong transaction và luôn ROLLBACK (không để lại dòng nào).
- Danh mục nhân bản (CoSo, MonHoc, KhoaHoc, TaiKhoan): so số dòng và checksum nội dung giữa các site (bỏ cột rowversion).

    python docs/evidence/scripts/real_frag.py [tên-thư-mục-kết-quả]
"""
import datetime
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
API = os.path.join(ROOT, "src", "api")
os.chdir(API)
sys.path.insert(0, API)
os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings"
import django

django.setup()
from django.conf import settings
from django.db import DatabaseError, connections, transaction

from core.sites.connections import get_site_database_alias

RUN = sys.argv[1] if len(sys.argv) > 1 else "2026-11-27-site-that"
now = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
FRAG_OUT = os.path.join(ROOT, "docs", "evidence", "TC-FRAG-01", RUN)
REP_OUT = os.path.join(ROOT, "docs", "evidence", "TC-REP-01", RUN)
os.makedirs(FRAG_OUT, exist_ok=True)
os.makedirs(REP_OUT, exist_ok=True)

up, down = [], []
for site in sorted(settings.SITE_DATABASE_ALIASES):
    try:
        with connections[get_site_database_alias(site)].cursor() as cursor:
            cursor.execute("SELECT 1")
        up.append(site)
    except Exception:  # noqa
        down.append(site)
connections.close_all()


def cur(site):
    return connections[get_site_database_alias(site)].cursor()


frag = {"run_at": now, "sites_read": up, "sites_unreachable": down, "sites": {}, "negative_tests": []}
ids = {"HocVien": {}, "LopHoc": {}, "GiaoVien": {}, "PhongHoc": {}}
for site in up:
    c = cur(site)
    info = {}
    c.execute("SELECT DB_NAME(), CAST(SERVERPROPERTY('ProductVersion') AS VARCHAR(30))")
    r = c.fetchone()
    info["database"], info["sql_server_version"] = r[0], r[1]
    c.execute("SELECT COUNT(*), SUM(CASE WHEN is_disabled=0 AND is_not_trusted=0 THEN 1 ELSE 0 END) "
              "FROM sys.check_constraints WHERE name LIKE N'CK[_]%[_]site[_]local'")
    r = c.fetchone()
    info["site_local_checks"] = {"total": int(r[0]), "enabled_and_trusted": int(r[1] or 0)}
    for table, key in (("HocVien", "ma_hoc_vien"), ("LopHoc", "ma_lop"), ("GiaoVien", "ma_giao_vien"), ("PhongHoc", "ma_phong")):
        c.execute(f"SELECT {key}, ma_co_so FROM dbo.{table}" + (" WHERE trang_thai <> 'da_chuyen_di'" if table == "HocVien" else ""))
        rows = c.fetchall()
        # Học viên: chỉ tính bản HIỆN HÀNH. Sau khi chuyển cơ sở, site nguồn giữ một bản lịch sử `da_chuyen_di` (đúng thiết kế),
        # nên cùng một mã có thể nằm ở hai site; điều cần đúng là mỗi mã chỉ có MỘT bản hiện hành.
        ids[table][site] = [str(a) for a, _ in rows]
        info[table] = {"rows": len(rows), "wrong_site": sum(1 for _, b in rows if b != site)}
        if table == "HocVien":
            c.execute("SELECT COUNT(*) FROM dbo.HocVien WHERE trang_thai = 'da_chuyen_di'")
            info[table]["ban_lich_su_da_chuyen_di"] = int(c.fetchone()[0])
    for table, parent, fk in (("DangKy", "LopHoc", "ma_lop"), ("DangKy", "HocVien", "ma_hoc_vien"), ("BuoiHoc", "LopHoc", "ma_lop")):
        c.execute(f"SELECT COUNT(*) FROM dbo.{table} t LEFT JOIN dbo.{parent} p ON p.{fk}=t.{fk} AND p.ma_co_so=t.ma_co_so WHERE p.{fk} IS NULL")
        info.setdefault("orphans", {})[f"{table}_without_{parent}_same_site"] = int(c.fetchone()[0])
    c.execute("SELECT COUNT(*) FROM dbo.DangKy WHERE ma_co_so <> %s", [site])
    info["DangKy_wrong_site"] = int(c.fetchone()[0])
    c.execute("SELECT COUNT(*) FROM dbo.DangKy")
    info["DangKy_rows"] = int(c.fetchone()[0])
    # Lớp còn mở: sĩ số lưu = số đăng ký còn hiệu lực. Lớp đã kết thúc: đăng ký chuyển sang hoan_thanh, sĩ số giữ nguyên số người đã học
    # (không đếm đăng ký đã huy), nên so riêng.
    c.execute("SELECT COUNT(*) FROM dbo.LopHoc l WHERE l.trang_thai <> 'ket_thuc' AND l.si_so_hien_tai <> (SELECT COUNT(*) FROM dbo.DangKy d "
              "WHERE d.ma_lop=l.ma_lop AND d.ma_co_so=l.ma_co_so AND d.trang_thai IN ('da_dang_ky','dang_hoc'))")
    info["open_classes_with_inconsistent_count"] = int(c.fetchone()[0])
    c.execute("SELECT COUNT(*) FROM dbo.LopHoc l WHERE l.trang_thai = 'ket_thuc' AND l.si_so_hien_tai <> (SELECT COUNT(*) FROM dbo.DangKy d "
              "WHERE d.ma_lop=l.ma_lop AND d.ma_co_so=l.ma_co_so AND d.trang_thai <> 'huy')")
    info["ended_classes_with_inconsistent_count"] = int(c.fetchone()[0])
    frag["sites"][site] = info

frag["disjoint_ids"] = {}
for table, per_site in ids.items():
    seen, dup = set(), set()
    for values in per_site.values():
        dup |= seen & set(values)
        seen |= set(values)
    frag["disjoint_ids"][table] = {"total_rows": sum(len(v) for v in per_site.values()), "duplicate_ids_across_sites": sorted(dup)[:5],
                                   "reconstructed_equals_sum": len(seen) == sum(len(v) for v in per_site.values())}


def attempt(site, label, sql, params):
    """Thử một ghi sai site; transaction luôn bị hủy, kể cả khi (không mong đợi) lệnh được chấp nhận."""
    entry = {"site": site, "case": label}
    alias = get_site_database_alias(site)
    try:
        with transaction.atomic(using=alias):
            with connections[alias].cursor() as cursor:
                cursor.execute(sql, params)
            transaction.set_rollback(True, using=alias)
        entry["rejected"] = False
        entry["detail"] = "lệnh được chấp nhận (KHÔNG mong đợi); đã ROLLBACK"
    except DatabaseError as exc:
        found = re.search(r"(CK_\w+|FK_\w+|PK_\w+|UQ_\w+)", str(exc))
        entry["rejected"] = True
        entry["constraint"] = found.group(1) if found else None
    frag["negative_tests"].append(entry)


for site in up:
    other = next((s for s in ("Q1", "Q7", "TD") if s != site), "Q1")
    attempt(site, f"Học viên có ma_co_so={other} ghi vào database của {site}",
            "INSERT dbo.HocVien(ma_hoc_vien, slug, ma_co_so, co_so_goc, ho_ten, ngay_nhap_hoc, trang_thai) "
            "VALUES (%s, %s, %s, %s, 'x', SYSUTCDATETIME(), 'dang_hoc')", [f"{other}-HV-ZZ0001", f"zz-sai-site-{site.lower()}", other, other])
    attempt(site, f"Lớp có ma_co_so={other} ghi vào database của {site}",
            "INSERT dbo.PhongHoc(ma_phong, ma_co_so, ten_phong, suc_chua, trang_thai) VALUES (%s, %s, 'x', 10, 'hoat_dong')",
            [f"{other}-PH-ZZ0001", other])
    attempt(site, f"Đăng ký ma_co_so={other} trong database của {site}",
            "INSERT dbo.DangKy(ma_dang_ky, ma_co_so, ma_hoc_vien, ma_lop, trang_thai) VALUES (%s, %s, 'x', 'y', 'da_dang_ky')",
            [f"{other}-DK-ZZ0001", other])
frag["negative_all_rejected"] = all(e["rejected"] for e in frag["negative_tests"]) and bool(frag["negative_tests"])
frag["verdict"] = bool(
    len(up) >= 2
    and all(s["site_local_checks"]["total"] == s["site_local_checks"]["enabled_and_trusted"] and s["site_local_checks"]["total"] > 0
            and all(s[t]["wrong_site"] == 0 for t in ("HocVien", "LopHoc", "GiaoVien", "PhongHoc"))
            and s["DangKy_wrong_site"] == 0 and all(v == 0 for v in s["orphans"].values()) and s["open_classes_with_inconsistent_count"] == 0 and s["ended_classes_with_inconsistent_count"] == 0
            for s in frag["sites"].values())
    and all(not v["duplicate_ids_across_sites"] and v["reconstructed_equals_sum"] for v in frag["disjoint_ids"].values())
    and frag["negative_all_rejected"])
json.dump(frag, open(os.path.join(FRAG_OUT, "results.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)

# Cột thời điểm ghi của riêng từng site (bản sao được chèn lúc đồng bộ nên khác nhau theo thiết kế), không so.
LOCAL_TIME_COLUMNS = {"ngay_tao", "cap_nhat_luc"}

# ---- danh mục nhân bản: số dòng và checksum nội dung (không in dữ liệu) ----
rep = {"run_at": now, "sites_read": up, "sites_unreachable": down, "tables": {}}
for table in ("CoSo", "MonHoc", "KhoaHoc", "TaiKhoan"):
    per_site = {}
    for site in up:
        c = cur(site)
        c.execute("SELECT c.name FROM sys.columns c WHERE c.object_id = OBJECT_ID(%s) AND c.system_type_id <> 189 ORDER BY c.column_id", [f"dbo.{table}"])
        columns = [r[0] for r in c.fetchall() if r[0] not in LOCAL_TIME_COLUMNS]
        c.execute(f"SELECT COUNT_BIG(*), CHECKSUM_AGG(BINARY_CHECKSUM({', '.join(columns)})) FROM dbo.{table}")
        r = c.fetchone()
        per_site[site] = {"rows": int(r[0]), "checksum": None if r[1] is None else int(r[1]), "columns_compared": len(columns)}
    values = {(v["rows"], v["checksum"], v["columns_compared"]) for v in per_site.values()}
    rep["tables"][table] = {"per_site": per_site, "identical": len(values) == 1}
rep["all_identical"] = all(t["identical"] for t in rep["tables"].values())
rep["excluded_columns"] = sorted(LOCAL_TIME_COLUMNS)
rep["note"] = ("MonHoc nhân bản bằng SQL Server transactional replication; KhoaHoc, TaiKhoan bằng cơ chế ứng dụng. Đây là đối chiếu trạng thái "
               "tại một thời điểm; chưa thử sửa một dòng rồi xem lan truyền.")
json.dump(rep, open(os.path.join(REP_OUT, "results.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print(json.dumps({"sites_read": up, "unreachable": down, "frag_verdict": frag["verdict"], "negative": [(e["site"], e["rejected"], e.get("constraint")) for e in frag["negative_tests"]],
                  "catalog": {k: (v["identical"], v["per_site"]) for k, v in rep["tables"].items()}}, ensure_ascii=False, indent=1))
