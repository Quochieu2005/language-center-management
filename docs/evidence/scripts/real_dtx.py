"""TC-DTX-01 (2PC qua MS DTC) giữa Q1 và TD THẬT, dùng service chuyển cơ sở của source.

Dùng học viên LAB đã nạp ở Q1 (`manage.py seed_lab_data --sites Q1 --apply`) chưa có đăng ký (không có công nợ):
  - Ca 1: Q1-HV-LAB06 chuyển Q1 → TD bằng 2PC (tạo đề nghị, duyệt, thực hiện qua service).
  - Ca 2: TD có sẵn hồ sơ xung đột cho Q1-HV-LAB07 ⇒ đích từ chối ⇒ cả hai site nguyên vẹn; gỡ xung đột rồi chạy lại ⇒ thành công.
Cần: MS DTC bật và cho phép giao dịch mạng ở cả hai máy, Linked Server LS_TD trên Q1, migration 50 ở cả hai site.
Không in thông tin đăng nhập. Kết quả: docs/evidence/TC-DTX-01/2026-11-27-q1-td/results.json.
"""
import datetime
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
API = os.path.join(ROOT, "src", "api")
os.chdir(API)
sys.path.insert(0, API)
os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings"
os.environ["TRANSFER_2PC_LINKED_SERVERS_JSON"] = json.dumps({"Q1": {"TD": "LS_TD"}})
import django

django.setup()
from django.db import connections

from core.academics.common import AcademicConflict
from core.academics.transfers import create_transfer_request, decide_transfer, execute_approved_transfer
from core.sites.connections import get_site_database_alias

RUN = sys.argv[1] if len(sys.argv) > 1 else "2026-11-27-q1-td"
OUT = os.path.join(ROOT, "docs", "evidence", "TC-DTX-01", RUN)
os.makedirs(OUT, exist_ok=True)
ADMIN = "Q1-TK-000001"


def q(site, sql, params=None):
    with connections[get_site_database_alias(site)].cursor() as cursor:
        cursor.execute(sql, params or [])
        try:
            return [tuple(r) for r in cursor.fetchall()]
        except Exception:  # noqa
            return []


def snapshot(student, transfer_id):
    out = {}
    for label, site in (("nguon_Q1", "Q1"), ("dich_TD", "TD")):
        out[label] = {
            "hoc_vien": [list(r) for r in q(site, "SELECT trang_thai, ma_tai_khoan FROM dbo.HocVien WHERE ma_hoc_vien=%s", [student])],
            "su_kien": [r[0] for r in q(site, "SELECT su_kien FROM dbo.LichSuChuyenCoSo WHERE ma_chuyen=%s AND site_ghi=%s ORDER BY ma_su_kien", [transfer_id, site])],
            "thong_bao": q(site, "SELECT COUNT(*) FROM dbo.ThongBao WHERE event_key=%s", ["transfer-received:" + transfer_id])[0][0],
            "giao_dich": [list(r) for r in q(site, "SELECT trang_thai, buoc_cuoi FROM dbo.GiaoDichChuyenCoSo WHERE ma_chuyen=%s", [transfer_id])],
        }
    return out


def open_and_approve(student_slug):
    """Dùng lại giao dịch đã duyệt còn mở của học viên (lần chạy trước dừng giữa chừng), nếu có."""
    existing = q("Q1", "SELECT ma_chuyen FROM dbo.GiaoDichChuyenCoSo g JOIN dbo.HocVien h ON h.ma_hoc_vien=g.ma_hoc_vien AND h.ma_co_so=g.co_so_nguon "
                       "WHERE h.slug=%s AND g.trang_thai='dang_xu_ly' AND g.buoc_cuoi='da_tiep_nhan'", [student_slug])
    if existing:
        return {"transfer_id": existing[0][0], "reused": True}
    created = create_transfer_request(source_site="Q1", student_slug=student_slug, target_site="TD", actor_id=ADMIN,
                                      remote_ip="127.0.0.1", reason="Kiểm chứng TC-DTX-01 (2PC) giữa Q1 và TD")
    decide_transfer(source_site="Q1", transfer_id=created["transfer_id"], actor_id=ADMIN, actor_role="admin_big",
                    actor_site=None, decision="approve", reason=None)
    return created


result = {"run_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
          "moi_truong": {"nguon": "Q1 (SQL Server 2022, máy DESKTOP-CK4K90F)", "dich": "TD (SQL Server 2022, máy DESKTOP-N47BBPH)",
                         "co_che": "BEGIN DISTRIBUTED TRANSACTION qua Linked Server LS_TD, MS DTC giữa hai máy thật, NoAuth (workgroup)"}}

# Ca 1: thành công
c1 = open_and_approve("lab-q1-hv-06")
before = snapshot("Q1-HV-LAB06", c1["transfer_id"])
res = execute_approved_transfer(source_site="Q1", transfer_id=c1["transfer_id"], actor_id=ADMIN)
result["ca1_thanh_cong"] = {"transfer_id": c1["transfer_id"], "truoc": before, "tra_ve": res, "sau": snapshot("Q1-HV-LAB06", c1["transfer_id"])}

# Ca 2: đích từ chối rồi chạy lại
c2 = open_and_approve("lab-q1-hv-07")
q("TD", "INSERT INTO dbo.HocVien(ma_hoc_vien, slug, ma_co_so, co_so_goc, ho_ten, ngay_nhap_hoc, trang_thai) "
        "VALUES ('Q1-HV-LAB07','lab-xung-dot-td','TD','TD',N'LAB xung đột', CONVERT(date,SYSUTCDATETIME()),'dang_hoc')")
before2 = snapshot("Q1-HV-LAB07", c2["transfer_id"])
try:
    execute_approved_transfer(source_site="Q1", transfer_id=c2["transfer_id"], actor_id=ADMIN)
    outcome = "không lỗi (sai)"
except AcademicConflict as exc:
    outcome = "AcademicConflict: " + str(exc)[:120]
after2 = snapshot("Q1-HV-LAB07", c2["transfer_id"])
q("TD", "DELETE FROM dbo.HocVien WHERE ma_hoc_vien='Q1-HV-LAB07' AND slug='lab-xung-dot-td'")
retry = execute_approved_transfer(source_site="Q1", transfer_id=c2["transfer_id"], actor_id=ADMIN)
result["ca2_dich_tu_choi_roi_chay_lai"] = {
    "transfer_id": c2["transfer_id"], "truoc": before2, "ket_qua_khi_xung_dot": outcome, "sau_khi_xung_dot": after2,
    "nguon_nguyen_ven": before2["nguon_Q1"] == after2["nguon_Q1"],
    "tra_ve_khi_chay_lai": retry, "cuoi": snapshot("Q1-HV-LAB07", c2["transfer_id"]),
}

k1 = result["ca1_thanh_cong"]
k2 = result["ca2_dich_tu_choi_roi_chay_lai"]
result["ket_luan"] = {
    "ca1": bool(res.get("complete") and res.get("mechanism") == "2PC"
                and k1["sau"]["nguon_Q1"]["hoc_vien"][0][0] == "da_chuyen_di" and k1["sau"]["dich_TD"]["hoc_vien"][0][0] == "dang_hoc"
                and k1["sau"]["nguon_Q1"]["giao_dich"] == [["hoan_tat", "hoan_tat"]] and k1["sau"]["dich_TD"]["thong_bao"] == 1),
    "ca2": bool(outcome.startswith("AcademicConflict") and k2["nguon_nguyen_ven"] and retry.get("complete")
                and k2["cuoi"]["dich_TD"]["hoc_vien"][0][0] == "dang_hoc" and k2["cuoi"]["nguon_Q1"]["hoc_vien"][0][0] == "da_chuyen_di"),
}
json.dump(result, open(os.path.join(OUT, "results.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2, default=str)
print(json.dumps(result["ket_luan"], ensure_ascii=False))
print(outcome)
