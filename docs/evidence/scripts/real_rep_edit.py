"""TC-REP-01 "sửa rồi xem lan truyền" cho KhoaHoc trên Q1 và TD thật (Q7 offline ⇒ phần Q7 xếp hàng đợi).

Sửa học phí chuẩn của MỘT khóa học thật thêm 1 đồng qua service ghi KhoaHoc của source (đúng đường API), đọc lại ở từng site,
rồi sửa trả về giá trị cũ và đọc lại. Học phí +1 đồng chỉ đổi trong vài giây và luôn được khôi phục (finally). Mỗi lần sửa
sinh thêm các thao tác chờ gửi sang Q7 (hàng đợi), sẽ được phát lại khi Q7 lên. Không in thông tin nhạy cảm.
Kết quả: docs/evidence/TC-REP-01/2026-11-27-site-that/propagation.json.
"""
import datetime
import json
import os
import sys
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
API = os.path.join(ROOT, "src", "api")
os.chdir(API)
sys.path.insert(0, API)
os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings"
import django

django.setup()
from django.db import connections

from core.catalog.course_services import update_shared_course
from core.sites.connections import get_site_database_alias

OUT = os.path.join(ROOT, "docs", "evidence", "TC-REP-01", "2026-11-27-site-that")
ADMIN = "Q1-TK-000001"


def q(site, sql, params=None):
    with connections[get_site_database_alias(site)].cursor() as cursor:
        cursor.execute(sql, params or [])
        return [tuple(r) for r in cursor.fetchall()]


def fee(site, slug):
    rows = q(site, "SELECT hoc_phi_chuan, phien_ban FROM dbo.KhoaHoc WHERE slug=%s", [slug])
    return {"hoc_phi_chuan": int(rows[0][0]), "phien_ban": int(rows[0][1])} if rows else None


slug, original = q("Q1", "SELECT TOP 1 slug, hoc_phi_chuan FROM dbo.KhoaHoc ORDER BY slug")[0]
original = int(original)
result = {"run_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "khoa_hoc": slug,
          "ghi_chu": "Học phí +1 đồng tạm thời rồi khôi phục; Q7 offline nên phần Q7 xếp hàng đợi.",
          "ban_dau": {"Q1": fee("Q1", slug), "TD": fee("TD", slug)}}


def edit(value, label):
    res = update_shared_course(slug=slug, patch={"hoc_phi_chuan": value}, idempotency_key=f"rep-{label}-{uuid.uuid4()}", actor_id=ADMIN)
    return {"complete": res.get("complete"), "missing_sites": res.get("missing_sites"), "sites": res.get("site_codes") or res.get("sites"),
            "doc_lai": {"Q1": fee("Q1", slug), "TD": fee("TD", slug)}}


restored = False
try:
    result["sua_len"] = edit(original + 1, "len")
finally:
    try:
        result["khoi_phuc"] = edit(original, "xuong")
        restored = True
    except Exception as exc:  # noqa
        result["loi_khoi_phuc"] = type(exc).__name__ + ": " + str(exc)[:200]
a, b, c = result["ban_dau"], result.get("sua_len"), result.get("khoi_phuc")
result["ket_luan"] = {
    "lan_truyen_len_TD": bool(b and b["doc_lai"]["Q1"]["hoc_phi_chuan"] == original + 1 and b["doc_lai"]["TD"]["hoc_phi_chuan"] == original + 1),
    "khoi_phuc_ca_hai_site": bool(c and c["doc_lai"]["Q1"]["hoc_phi_chuan"] == original and c["doc_lai"]["TD"]["hoc_phi_chuan"] == original),
    "q7_xep_hang_doi": bool(b and "Q7" in (b.get("missing_sites") or [])),
    "da_khoi_phuc": restored,
}
os.makedirs(OUT, exist_ok=True)
json.dump(result, open(os.path.join(OUT, "propagation.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2, default=str)
print(json.dumps(result["ket_luan"], ensure_ascii=False))
print("khoa hoc:", slug, "| hoc phi goc:", original)
