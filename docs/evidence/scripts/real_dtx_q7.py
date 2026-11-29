"""TC-DTX-01 (2PC qua MS DTC) giữa Q1 và Q7 thật, hai chiều, dùng service chuyển cơ sở của source.

Cần: MS DTC của Q7 (SQL Server Linux) đã cấu hình theo docs/QLTTNN-Q7-MSDTC-Linux.md; Linked Server LS_Q7 trên Q1 có `rpc out`;
migration 50 ở cả hai site. Học viên LAB: Q1-HV-LAB07 (đang `dang_hoc` ở Q1, chưa có đăng ký, không công nợ).
  - Chiều 1 (đẩy, Q1 điều phối): Q1-HV-LAB07 Q1 → Q7.
  - Chiều 2 (kéo, Q1 điều phối qua LS_Q7): Q1-HV-LAB07 Q7 → Q1 (nhánh quay lại cơ sở cũ).
Trước khi chạy, kịch bản thử `BEGIN DISTRIBUTED TRANSACTION` đơn giản qua LS_Q7; nếu chưa được thì dừng và in lỗi gốc.
Kết quả: docs/evidence/TC-DTX-01/2026-11-29-q1-q7/results.json (không ghi host hay thông tin đăng nhập).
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
os.environ["TRANSFER_2PC_LINKED_SERVERS_JSON"] = json.dumps({"Q1": {"Q7": "LS_Q7"}})
os.environ["TRANSFER_2PC_PULL_LINKED_SERVERS_JSON"] = json.dumps({"Q1": {"Q7": "LS_Q7"}})
import django

django.setup()
import pyodbc
from django.db import connections

from core.academics.common import AcademicConflict
from core.academics.transfers import create_transfer_request, decide_transfer, execute_approved_transfer
from core.sites.connections import get_site_database_alias

OUT = os.path.join(ROOT, "docs", "evidence", "TC-DTX-01", "2026-11-29-q1-q7")
os.makedirs(OUT, exist_ok=True)
ADMIN = "Q1-TK-000001"
STUDENT = "Q1-HV-LAB07"


def q(site, sql, params=None):
    with connections[get_site_database_alias(site)].cursor() as cursor:
        cursor.execute(sql, params or [])
        try:
            return [tuple(r) for r in cursor.fetchall()]
        except Exception:  # noqa
            return []


# 0. kiểm tra DTC đơn giản
q1 = connections[get_site_database_alias("Q1")].settings_dict
probe = pyodbc.connect("DRIVER={ODBC Driver 18 for SQL Server};SERVER=%s,%s;DATABASE=%s;Trusted_Connection=yes;Encrypt=yes;TrustServerCertificate=yes"
                       % (q1["HOST"], q1["PORT"], q1["NAME"]), autocommit=True).cursor()
try:
    probe.execute("SET NOCOUNT ON; SET XACT_ABORT ON; BEGIN DISTRIBUTED TRANSACTION; SELECT TOP 1 1 FROM LS_Q7.QLTTNN_Q7.dbo.CoSo; COMMIT TRANSACTION;")
except Exception as exc:  # noqa
    sys.exit("DTC Q1 -> Q7 chưa chạy được: " + [p[-260:] for p in str(exc).split("; [")][-1])


def snapshot(transfer_id):
    out = {}
    for label, site in (("Q1", "Q1"), ("Q7", "Q7")):
        out[label] = {
            "hoc_vien": [r[0] for r in q(site, "SELECT trang_thai FROM dbo.HocVien WHERE ma_hoc_vien=%s", [STUDENT])],
            "su_kien": [r[0] for r in q(site, "SELECT su_kien FROM dbo.LichSuChuyenCoSo WHERE ma_chuyen=%s AND site_ghi=%s ORDER BY ma_su_kien", [transfer_id, site])],
            "giao_dich": [list(r) for r in q(site, "SELECT trang_thai, buoc_cuoi FROM dbo.GiaoDichChuyenCoSo WHERE ma_chuyen=%s", [transfer_id])],
            "thong_bao": q(site, "SELECT COUNT(*) FROM dbo.ThongBao WHERE event_key=%s", ["transfer-received:" + transfer_id])[0][0],
        }
    return out


def run(source, target, label):
    slug = q(source, "SELECT slug FROM dbo.HocVien WHERE ma_hoc_vien=%s AND ma_co_so=%s", [STUDENT, source])[0][0]
    created = create_transfer_request(source_site=source, student_slug=slug, target_site=target, actor_id=ADMIN, remote_ip="127.0.0.1",
                                      reason=f"Kiểm chứng TC-DTX-01 {label} giữa Q1 và Q7 bằng 2PC")
    tid = created["transfer_id"]
    decide_transfer(source_site=source, transfer_id=tid, actor_id=ADMIN, actor_role="admin_big", actor_site=None, decision="approve", reason=None)
    before = snapshot(tid)
    try:
        res = execute_approved_transfer(source_site=source, transfer_id=tid, actor_id=ADMIN)
    except Exception as exc:  # noqa
        res = {"loi": type(exc).__name__ + ": " + str(exc)[:160]}
    return {"transfer_id": tid, "truoc": before, "tra_ve": res, "sau": snapshot(tid)}


result = {"run_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
          "moi_truong": {"Q1": "Windows, SQL Server 2022", "Q7": "SQL Server 2022 trên Linux trong Docker, MS DTC cấu hình theo docs/QLTTNN-Q7-MSDTC-Linux.md"}}
result["chieu_1_day_Q1_to_Q7"] = run("Q1", "Q7", "chiều đẩy Q1 → Q7")
result["chieu_2_keo_Q7_to_Q1"] = run("Q7", "Q1", "chiều kéo Q7 → Q1")
a, b = result["chieu_1_day_Q1_to_Q7"], result["chieu_2_keo_Q7_to_Q1"]
result["ket_luan"] = {
    "chieu_1": bool(a["tra_ve"].get("complete") and a["tra_ve"].get("mechanism") == "2PC"
                    and a["sau"]["Q1"]["hoc_vien"] == ["da_chuyen_di"] and a["sau"]["Q7"]["hoc_vien"] == ["dang_hoc"]),
    "chieu_2": bool(b["tra_ve"].get("complete") and b["tra_ve"].get("mechanism") == "2PC"
                    and b["sau"]["Q7"]["hoc_vien"] == ["da_chuyen_di"] and b["sau"]["Q1"]["hoc_vien"] == ["dang_hoc"]),
}
json.dump(result, open(os.path.join(OUT, "results.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2, default=str)
print(json.dumps(result["ket_luan"], ensure_ascii=False))
