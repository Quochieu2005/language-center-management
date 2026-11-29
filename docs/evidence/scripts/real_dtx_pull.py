"""TC-DTX-01 chiều ngược TD → Q1 bằng 2PC ở chế độ "kéo": Q1 (site đích) điều phối qua Linked Server LS_TD, không cần Linked Server từ TD sang Q1.

Dùng học viên LAB đang ở TD (đã chuyển Q1 → TD ở lần chạy trước), hồ sơ cũ `da_chuyen_di` ở Q1:
  - Ca 1: ép đích từ chối (hồ sơ ở Q1 tạm đặt `dang_hoc`, lệnh luôn khôi phục) ⇒ hủy toàn bộ, TD và Q1 nguyên vẹn.
  - Ca 2: chuyển thành công Q1-HV-LAB07 TD → Q1 (nhánh quay lại cơ sở cũ).
Cần: MS DTC cho phép giao dịch mạng ở cả hai máy, migration 50 ở cả hai site, LS_TD trên Q1. Kết quả: results-pull.json.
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
os.environ["TRANSFER_2PC_PULL_LINKED_SERVERS_JSON"] = json.dumps({"Q1": {"TD": "LS_TD"}})
import django

django.setup()
from django.db import connections

from core.academics.common import AcademicConflict
from core.academics.transfers import create_transfer_request, decide_transfer, execute_approved_transfer
from core.sites.connections import get_site_database_alias

OUT = os.path.join(ROOT, "docs", "evidence", "TC-DTX-01", "2026-11-27-q1-td")
ADMIN = "Q1-TK-000001"
STUDENT = "Q1-HV-LAB07"


def q(site, sql, params=None):
    with connections[get_site_database_alias(site)].cursor() as cursor:
        cursor.execute(sql, params or [])
        try:
            return [tuple(r) for r in cursor.fetchall()]
        except Exception:  # noqa
            return []


def snapshot(transfer_id):
    out = {}
    for label, site in (("nguon_TD", "TD"), ("dich_Q1", "Q1")):
        out[label] = {
            "hoc_vien": [list(r) for r in q(site, "SELECT trang_thai FROM dbo.HocVien WHERE ma_hoc_vien=%s", [STUDENT])],
            "su_kien": [r[0] for r in q(site, "SELECT su_kien FROM dbo.LichSuChuyenCoSo WHERE ma_chuyen=%s AND site_ghi=%s ORDER BY ma_su_kien", [transfer_id, site])],
            "giao_dich": [list(r) for r in q(site, "SELECT trang_thai, buoc_cuoi FROM dbo.GiaoDichChuyenCoSo WHERE ma_chuyen=%s", [transfer_id])],
            "thong_bao": q(site, "SELECT COUNT(*) FROM dbo.ThongBao WHERE event_key=%s", ["transfer-received:" + transfer_id])[0][0],
        }
    return out


slug = q("TD", "SELECT slug FROM dbo.HocVien WHERE ma_hoc_vien=%s AND ma_co_so='TD'", [STUDENT])[0][0]
existing = q("TD", "SELECT ma_chuyen FROM dbo.GiaoDichChuyenCoSo WHERE ma_hoc_vien=%s AND trang_thai='dang_xu_ly' AND buoc_cuoi='da_tiep_nhan'", [STUDENT])
if existing:
    tid = existing[0][0]
else:
    created = create_transfer_request(source_site="TD", student_slug=slug, target_site="Q1", actor_id=ADMIN, remote_ip="127.0.0.1",
                                      reason="Kiểm chứng TC-DTX-01 chiều ngược TD → Q1 bằng 2PC (Q1 điều phối)")
    tid = created["transfer_id"]
    decide_transfer(source_site="TD", transfer_id=tid, actor_id=ADMIN, actor_role="admin_big", actor_site=None, decision="approve", reason=None)

result = {"run_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "transfer_id": tid,
          "moi_truong": {"nguon": "TD (DESKTOP-N47BBPH)", "dich_dieu_phoi": "Q1 (DESKTOP-CK4K90F)", "co_che": "BEGIN DISTRIBUTED TRANSACTION do Q1 mở, gọi TD qua LS_TD (đã có), MS DTC giữa hai máy thật"}}

# Ca 1: đích từ chối. Hồ sơ cũ ở Q1 tạm đặt 'dang_hoc' (mô phỏng đích đã có hồ sơ khác); luôn khôi phục.
before1 = snapshot(tid)
q("Q1", "UPDATE dbo.HocVien SET trang_thai='dang_hoc' WHERE ma_hoc_vien=%s AND ma_co_so='Q1' AND trang_thai='da_chuyen_di'", [STUDENT])
try:
    try:
        execute_approved_transfer(source_site="TD", transfer_id=tid, actor_id=ADMIN)
        outcome = "không lỗi (sai)"
    except AcademicConflict as exc:
        outcome = "AcademicConflict: " + str(exc)[:110]
finally:
    q("Q1", "UPDATE dbo.HocVien SET trang_thai='da_chuyen_di' WHERE ma_hoc_vien=%s AND ma_co_so='Q1' AND trang_thai='dang_hoc'", [STUDENT])
after1 = snapshot(tid)
result["ca1_dich_tu_choi"] = {"truoc": before1, "ket_qua": outcome, "sau": after1,
                              "nguon_TD_nguyen_ven": before1["nguon_TD"] == after1["nguon_TD"],
                              "ho_so_Q1_ve_lai_da_chuyen_di": after1["dich_Q1"]["hoc_vien"] == [["da_chuyen_di"]]}

# Ca 2: thành công
try:
    res = execute_approved_transfer(source_site="TD", transfer_id=tid, actor_id=ADMIN)
except Exception as exc:  # noqa
    res = {"loi": type(exc).__name__ + ": " + str(exc)[:200]}
result["ca2_thanh_cong"] = {"tra_ve": res, "sau": snapshot(tid)}
s = result["ca2_thanh_cong"]["sau"]
c1 = result["ca1_dich_tu_choi"]
result["ket_luan"] = {
    "ca1": bool(outcome.startswith("AcademicConflict") and c1["nguon_TD_nguyen_ven"] and c1["ho_so_Q1_ve_lai_da_chuyen_di"]),
    "ca2": bool(res.get("complete") and res.get("mechanism") == "2PC" and s["nguon_TD"]["hoc_vien"] == [["da_chuyen_di"]]
                and s["dich_Q1"]["hoc_vien"] == [["dang_hoc"]] and s["nguon_TD"]["giao_dich"] == [["hoan_tat", "hoan_tat"]]
                and s["dich_Q1"]["thong_bao"] == 1),
}
json.dump(result, open(os.path.join(OUT, "results-pull.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2, default=str)
print(json.dumps(result["ket_luan"], ensure_ascii=False))
print(outcome)
print(res)
