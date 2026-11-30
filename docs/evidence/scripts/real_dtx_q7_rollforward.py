"""TC-DTX-01 giữa Q1 và Q7 bằng ĐƯỜNG PHỤC HỒI TIẾN (không 2PC): phương án khi MS DTC không dùng được.

Không đặt TRANSFER_2PC_*: ứng dụng chạy từng bước là transaction cục bộ ở từng site (đích tạo hồ sơ `bao_luu`, nguồn đánh dấu
`da_chuyen_di`, đích kích hoạt), có sự kiện để chạy tiếp khi lỗi. Học viên LAB Q1-HV-LAB07 (đang `dang_hoc` ở Q7 sau lần chạy 2PC):
chiều 1 Q7 → Q1, chiều 2 Q1 → Q7. Kết quả: docs/evidence/TC-DTX-01/2026-11-29-q1-q7/phuc-hoi-tien.json.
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
os.environ["TRANSFER_2PC_LINKED_SERVERS_JSON"] = "{}"
os.environ["TRANSFER_2PC_PULL_LINKED_SERVERS_JSON"] = "{}"
import django

django.setup()
from django.db import connections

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
                "giao_dich": [list(r) for r in q(s, "SELECT trang_thai, buoc_cuoi FROM dbo.GiaoDichChuyenCoSo WHERE ma_chuyen=%s", [tid])],
                "thong_bao": q(s, "SELECT COUNT(*) FROM dbo.ThongBao WHERE event_key=%s", ["transfer-received:" + tid])[0][0]}
            for s in ("Q1", "Q7")}


def run(source, target):
    slug = q(source, "SELECT slug FROM dbo.HocVien WHERE ma_hoc_vien=%s AND ma_co_so=%s", [STUDENT, source])[0][0]
    created = create_transfer_request(source_site=source, student_slug=slug, target_site=target, actor_id=ADMIN, remote_ip="127.0.0.1",
                                      reason=f"Kiểm chứng đường phục hồi tiến {source} → {target}")
    tid = created["transfer_id"]
    decide_transfer(source_site=source, transfer_id=tid, actor_id=ADMIN, actor_role="admin_big", actor_site=None, decision="approve", reason=None)
    res = execute_approved_transfer(source_site=source, transfer_id=tid, actor_id=ADMIN)
    return {"transfer_id": tid, "tra_ve": res, "sau": snap(tid)}


result = {"run_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
          "co_che": "phục hồi tiến về phía trước (transaction cục bộ từng bước, không 2PC)"}
result["chieu_1_Q7_to_Q1"] = run("Q7", "Q1")
result["chieu_2_Q1_to_Q7"] = run("Q1", "Q7")
a, b = result["chieu_1_Q7_to_Q1"], result["chieu_2_Q1_to_Q7"]
result["ket_luan"] = {
    "chieu_1": bool(a["tra_ve"].get("complete") and "mechanism" not in a["tra_ve"]
                    and a["sau"]["Q7"]["hoc_vien"] == ["da_chuyen_di"] and a["sau"]["Q1"]["hoc_vien"] == ["dang_hoc"] and a["sau"]["Q1"]["thong_bao"] == 1),
    "chieu_2": bool(b["tra_ve"].get("complete") and "mechanism" not in b["tra_ve"]
                    and b["sau"]["Q1"]["hoc_vien"] == ["da_chuyen_di"] and b["sau"]["Q7"]["hoc_vien"] == ["dang_hoc"] and b["sau"]["Q7"]["thong_bao"] == 1),
}
json.dump(result, open(os.path.join(OUT, "phuc-hoi-tien.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2, default=str)
print(json.dumps(result["ket_luan"], ensure_ascii=False))
