"""TC-DTX-01 chạy lại ngày 16/12/2026: chuyển TD -> Q1 bằng 2PC (MS DTC) ở chế độ "kéo", Q1 (site đích) điều phối qua LS_TD.

Học viên LAB Q1-HV-LAB09 đang `dang_hoc` ở TD (không có đăng ký/công nợ), hồ sơ cũ `da_chuyen_di` ở Q1 (nhánh quay lại cơ sở cũ).
Đi đúng service của source: tạo đề nghị tại TD -> duyệt (Admin Big) -> Coordinator thực hiện. Thêm một chuyển cơ sở hoàn tất
(lịch sử append-only, không xóa được). Kết quả: docs/evidence/TC-DTX-01/2026-12-16-q1-td/results.json. Không in thông tin đăng nhập.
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

from core.academics.transfers import create_transfer_request, decide_transfer, execute_approved_transfer
from core.sites.connections import get_site_database_alias

OUT = os.path.join(ROOT, "docs", "evidence", "TC-DTX-01", "2026-12-16-q1-td")
os.makedirs(OUT, exist_ok=True)
STUDENT = "Q1-HV-LAB09"
ADMIN = "Q1-TK-000001"


def q(site, sql, params=None):
    with connections[get_site_database_alias(site)].cursor() as cursor:
        cursor.execute(sql, params or [])
        try:
            return [tuple(r) for r in cursor.fetchall()]
        except Exception:  # noqa
            return []


def snapshot(tid=None):
    out = {}
    for label, site in (("nguon_TD", "TD"), ("dich_Q1", "Q1")):
        out[label] = {"hoc_vien": [list(r) for r in q(site, "SELECT trang_thai, ma_tai_khoan FROM dbo.HocVien WHERE ma_hoc_vien=%s", [STUDENT])]}
        out[label]["so_ho_so"] = len(out[label]["hoc_vien"])
        if tid:
            out[label]["su_kien"] = [r[0] for r in q(site, "SELECT su_kien FROM dbo.LichSuChuyenCoSo WHERE ma_chuyen=%s AND site_ghi=%s ORDER BY ma_su_kien", [tid, site])]
            out[label]["giao_dich"] = [list(r) for r in q(site, "SELECT trang_thai, buoc_cuoi FROM dbo.GiaoDichChuyenCoSo WHERE ma_chuyen=%s", [tid])]
            out[label]["thong_bao"] = q(site, "SELECT COUNT(*) FROM dbo.ThongBao WHERE event_key=%s", ["transfer-received:" + tid])[0][0]
    return out


slug = q("TD", "SELECT slug FROM dbo.HocVien WHERE ma_hoc_vien=%s AND ma_co_so='TD'", [STUDENT])[0][0]
before = snapshot()
created = create_transfer_request(source_site="TD", student_slug=slug, target_site="Q1", actor_id=ADMIN, remote_ip="127.0.0.1",
                                  reason="Chạy lại TC-DTX-01 chiều TD -> Q1 bằng 2PC (16/12/2026)")
tid = created["transfer_id"]
decide_transfer(source_site="TD", transfer_id=tid, actor_id=ADMIN, actor_role="admin_big", actor_site=None, decision="approve", reason=None)
result = {"run_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "transfer_id": tid,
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
    and s["nguon_TD"]["hoc_vien"][0][0] == "da_chuyen_di" and s["dich_Q1"]["hoc_vien"][0][0] == "dang_hoc"
    and s["dich_Q1"]["so_ho_so"] == 1 and s["nguon_TD"]["so_ho_so"] == 1
    and s["nguon_TD"]["giao_dich"] == [["hoan_tat", "hoan_tat"]]
    and s["nguon_TD"]["hoc_vien"][0][1] == s["dich_Q1"]["hoc_vien"][0][1] == before["nguon_TD"]["hoc_vien"][0][1])
json.dump(result, open(os.path.join(OUT, "results.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2, default=str)
print(json.dumps({"ket_luan": result["ket_luan"], "transfer": tid, "tra_ve": result.get("tra_ve"), "loi": result.get("loi"),
                  "truoc": before, "sau": result["sau"]}, ensure_ascii=False, indent=1, default=str))
