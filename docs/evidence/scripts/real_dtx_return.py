"""[KHÔNG DÙNG NỮA: mọi lời gọi qua LS_Q1 từ tài khoản ứng dụng của TD bị 7416. Chiều ngược chạy bằng real_dtx_pull.py (Q1 điều phối); xem README của TC-DTX-01 Q1+TD.]
TC-DTX-01 chiều ngược TD → Q1 bằng 2PC (MS DTC), nhánh "học viên quay lại cơ sở cũ", trên máy thật.

Học viên Q1-HV-LAB06 (LAB, đã chuyển Q1 → TD ở lần chạy trước, nay `dang_hoc` ở TD, hồ sơ cũ `da_chuyen_di` ở Q1) quay về Q1.
Nguồn là TD; TD gọi Q1 qua Linked Server LS_Q1 (tài khoản dtx_link chỉ được gọi sp_chuyen_co_so_nhan_2pc).
Kết quả: results-return.json cạnh bản Q1 → TD.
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
os.environ["TRANSFER_2PC_LINKED_SERVERS_JSON"] = json.dumps({"Q1": {"TD": "LS_TD"}, "TD": {"Q1": "LS_Q1"}})
import django

django.setup()
from django.db import connections

from core.academics.transfers import create_transfer_request, decide_transfer, execute_approved_transfer
from core.sites.connections import get_site_database_alias

OUT = os.path.join(ROOT, "docs", "evidence", "TC-DTX-01", "2026-11-27-q1-td")
STUDENT = "Q1-HV-LAB06"
ADMIN = "Q1-TK-000001"


def q(site, sql, params=None):
    with connections[get_site_database_alias(site)].cursor() as cursor:
        cursor.execute(sql, params or [])
        try:
            return [tuple(r) for r in cursor.fetchall()]
        except Exception:  # noqa
            return []


def snapshot(transfer_id=None):
    out = {}
    for label, site in (("nguon_TD", "TD"), ("dich_Q1", "Q1")):
        out[label] = {
            "hoc_vien": [list(r) for r in q(site, "SELECT trang_thai, ma_tai_khoan FROM dbo.HocVien WHERE ma_hoc_vien=%s", [STUDENT])],
            "so_ho_so": q(site, "SELECT COUNT(*) FROM dbo.HocVien WHERE ma_hoc_vien=%s", [STUDENT])[0][0],
        }
        if transfer_id:
            out[label]["su_kien"] = [r[0] for r in q(site, "SELECT su_kien FROM dbo.LichSuChuyenCoSo WHERE ma_chuyen=%s AND site_ghi=%s ORDER BY ma_su_kien", [transfer_id, site])]
            out[label]["giao_dich"] = [list(r) for r in q(site, "SELECT trang_thai, buoc_cuoi FROM dbo.GiaoDichChuyenCoSo WHERE ma_chuyen=%s", [transfer_id])]
            out[label]["thong_bao"] = q(site, "SELECT COUNT(*) FROM dbo.ThongBao WHERE event_key=%s", ["transfer-received:" + transfer_id])[0][0]
    return out


slug = q("TD", "SELECT slug FROM dbo.HocVien WHERE ma_hoc_vien=%s AND ma_co_so='TD'", [STUDENT])[0][0]
before = snapshot()
existing = q("TD", "SELECT ma_chuyen FROM dbo.GiaoDichChuyenCoSo WHERE ma_hoc_vien=%s AND trang_thai='dang_xu_ly' AND buoc_cuoi='da_tiep_nhan'", [STUDENT])
if existing:  # lần chạy trước dừng giữa chừng (thiếu ánh xạ đăng nhập của LS_Q1): chạy tiếp giao dịch đã duyệt
    tid = existing[0][0]
else:
    created = create_transfer_request(source_site="TD", student_slug=slug, target_site="Q1", actor_id=ADMIN, remote_ip="127.0.0.1",
                                      reason="Kiểm chứng TC-DTX-01 chiều ngược TD → Q1 bằng 2PC")
    tid = created["transfer_id"]
    decide_transfer(source_site="TD", transfer_id=tid, actor_id=ADMIN, actor_role="admin_big", actor_site=None, decision="approve", reason=None)
result = {"run_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "transfer_id": tid,
          "moi_truong": {"nguon": "TD (DESKTOP-N47BBPH)", "dich": "Q1 (DESKTOP-CK4K90F)", "co_che": "2PC qua MS DTC, LS_Q1 trên TD, tài khoản dtx_link chỉ gọi một thủ tục"},
          "truoc": before}
try:
    res = execute_approved_transfer(source_site="TD", transfer_id=tid, actor_id=ADMIN)
    result["tra_ve"] = res
except Exception as exc:  # noqa
    result["loi"] = type(exc).__name__ + ": " + str(exc)[:200]
    res = {}
result["sau"] = snapshot(tid)
s = result["sau"]
result["ket_luan"] = bool(
    res.get("complete") and res.get("mechanism") == "2PC"
    and s["nguon_TD"]["hoc_vien"] and s["nguon_TD"]["hoc_vien"][0][0] == "da_chuyen_di"
    and s["dich_Q1"]["hoc_vien"] and s["dich_Q1"]["hoc_vien"][0][0] == "dang_hoc" and s["dich_Q1"]["so_ho_so"] == 1
    and s["nguon_TD"]["giao_dich"] == [["hoan_tat", "hoan_tat"]])
json.dump(result, open(os.path.join(OUT, "results-return.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2, default=str)
print(json.dumps({"ket_luan": result["ket_luan"], "tra_ve": result.get("tra_ve"), "loi": result.get("loi")}, ensure_ascii=False))
