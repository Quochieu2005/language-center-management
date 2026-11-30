"""TC-DTX-01 giữa Q1 và Q7: đích (Q7) từ chối ⇒ cả hai site nguyên vẹn, rồi gỡ xung đột và chạy lại thành công.

Học viên LAB Q1-HV-LAB07 (đang `dang_hoc` ở Q1; hồ sơ lịch sử `da_chuyen_di` ở Q7 sau lần chạy real_dtx_q7.py). Hồ sơ ở Q7 được TẠM đặt
`dang_hoc` (mô phỏng đích đã có hồ sơ khác), lệnh luôn khôi phục về `da_chuyen_di`. Kết quả: docs/evidence/TC-DTX-01/2026-11-29-q1-q7/conflict.json.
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
from django.db import connections

from core.academics.common import AcademicConflict
from core.academics.transfers import create_transfer_request, decide_transfer, execute_approved_transfer
from core.sites.connections import get_site_database_alias

OUT = os.path.join(ROOT, "docs", "evidence", "TC-DTX-01", "2026-11-29-q1-q7")
ADMIN = "Q1-TK-000001"
STUDENT = "Q1-HV-LAB07"


def q(site, sql, params=None):
    with connections[get_site_database_alias(site)].cursor() as cursor:
        cursor.execute(sql, params or [])
        try:
            return [tuple(r) for r in cursor.fetchall()]
        except Exception:  # noqa
            return []


def snap(tid):
    return {s: {"hoc_vien": [r[0] for r in q(s, "SELECT trang_thai FROM dbo.HocVien WHERE ma_hoc_vien=%s", [STUDENT])],
                "su_kien": [r[0] for r in q(s, "SELECT su_kien FROM dbo.LichSuChuyenCoSo WHERE ma_chuyen=%s AND site_ghi=%s ORDER BY ma_su_kien", [tid, s])],
                "giao_dich": [list(r) for r in q(s, "SELECT trang_thai, buoc_cuoi FROM dbo.GiaoDichChuyenCoSo WHERE ma_chuyen=%s", [tid])]}
            for s in ("Q1", "Q7")}


slug = q("Q1", "SELECT slug FROM dbo.HocVien WHERE ma_hoc_vien=%s AND ma_co_so='Q1'", [STUDENT])[0][0]
created = create_transfer_request(source_site="Q1", student_slug=slug, target_site="Q7", actor_id=ADMIN, remote_ip="127.0.0.1",
                                  reason="Kiểm chứng TC-DTX-01: Q7 từ chối rồi chạy lại")
tid = created["transfer_id"]
decide_transfer(source_site="Q1", transfer_id=tid, actor_id=ADMIN, actor_role="admin_big", actor_site=None, decision="approve", reason=None)
before = snap(tid)
q("Q7", "UPDATE dbo.HocVien SET trang_thai='dang_hoc' WHERE ma_hoc_vien=%s AND ma_co_so='Q7' AND trang_thai='da_chuyen_di'", [STUDENT])
try:
    try:
        execute_approved_transfer(source_site="Q1", transfer_id=tid, actor_id=ADMIN)
        outcome = "không lỗi (sai)"
    except AcademicConflict as exc:
        outcome = "AcademicConflict: " + str(exc)[:110]
finally:
    q("Q7", "UPDATE dbo.HocVien SET trang_thai='da_chuyen_di' WHERE ma_hoc_vien=%s AND ma_co_so='Q7' AND trang_thai='dang_hoc'", [STUDENT])
after = snap(tid)
retry = execute_approved_transfer(source_site="Q1", transfer_id=tid, actor_id=ADMIN)
final = snap(tid)
result = {"run_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "transfer_id": tid, "truoc": before,
          "ket_qua_khi_Q7_tu_choi": outcome, "sau_khi_tu_choi": after,
          "Q1_nguyen_ven": before["Q1"] == after["Q1"], "Q7_ve_lai_da_chuyen_di": after["Q7"]["hoc_vien"] == ["da_chuyen_di"],
          "chay_lai": retry, "cuoi": final}
result["ket_luan"] = bool(outcome.startswith("AcademicConflict") and result["Q1_nguyen_ven"] and result["Q7_ve_lai_da_chuyen_di"]
                          and retry.get("complete") and final["Q1"]["hoc_vien"] == ["da_chuyen_di"] and final["Q7"]["hoc_vien"] == ["dang_hoc"])
json.dump(result, open(os.path.join(OUT, "conflict.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2, default=str)
print(json.dumps({"ket_luan": result["ket_luan"], "outcome": outcome}, ensure_ascii=False))
