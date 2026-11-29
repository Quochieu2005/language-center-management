"""TC-SYNC-01, phần PHỤC HỒI trên ba site thật sau khi Q7 mở lại: đọc bài Blog LAB ở ba site, rồi dọn (xóa bài và danh mục qua đường ghi Blog).

Bối cảnh (ghi từ lần chạy worker lúc Q7 mở lại, 29/11/2026): hàng đợi Blog có 4 mục (tạo danh mục, tạo bài, sửa lần 1, sửa lần 2) chờ từ lần
chạy khi Q7 và TD offline (27/11); worker `reconcile_pending_blog_writes` hoàn tất cả 4, hàng đợi về 0. Hàng đợi tài khoản tới Q7 (11 tài khoản)
cũng được giao hết. Kịch bản này đọc trạng thái hiện tại ở ba site, xác nhận hội tụ, rồi xóa dữ liệu LAB (bài trước, danh mục sau).
Kết quả: docs/evidence/TC-SYNC-01/2026-11-27-site-that/phuc-hoi.json.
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

from core.blog import sync_queue
from core.blog.write_services import delete_blog_article, delete_blog_category
from core.sites.connections import get_site_database_alias

OUT = os.path.join(ROOT, "docs", "evidence", "TC-SYNC-01", "2026-11-27-site-that")
ADMIN = "Q1-TK-000001"
SITES = ("Q1", "TD", "Q7")


def q(site, sql, params=None):
    with connections[get_site_database_alias(site)].cursor() as cursor:
        cursor.execute(sql, params or [])
        return [tuple(r) for r in cursor.fetchall()]


def state():
    out = {}
    for site in SITES:
        out[site] = {
            "bai_lab": [list(r) for r in q(site, "SELECT tieu_de, trang_thai FROM dbo.BaiVietBlog WHERE slug='lab-bai-ev'")],
            "danh_muc_lab": [r[0] for r in q(site, "SELECT slug FROM dbo.DanhMucBlog WHERE slug='lab-ev'")],
            "tong_bai": q(site, "SELECT COUNT(*) FROM dbo.BaiVietBlog")[0][0],
        }
    return out


result = {"run_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
          "ghi_chu_worker": "Worker hoàn tất 4/4 mục, hàng đợi Blog về 0; hàng đợi tài khoản tới Q7 giao hết 11 tài khoản (quan sát lúc chạy worker).",
          "hang_doi_blog_hien_tai": sync_queue.status()}
result["hoi_tu"] = state()
titles = {site: [row[0] for row in result["hoi_tu"][site]["bai_lab"]] for site in SITES}
result["hoi_tu_xac_nhan"] = {
    "ca_ba_site_co_bai": all(len(v) == 1 for v in titles.values()),
    "cung_tieu_de_lan_2": len({tuple(v) for v in titles.values()}) == 1 and "lan 2" in (titles["Q1"][0] if titles["Q1"] else ""),
    "tieu_de": titles["Q1"][0] if titles["Q1"] else None,
}
try:
    result["xoa_bai"] = {k: v for k, v in delete_blog_article(slug="lab-bai-ev", idempotency_key=f"sync-clean-art-{uuid.uuid4()}", actor_id=ADMIN).items()
                         if k in ("complete", "missing_sites", "sites", "deleted")}
    result["xoa_danh_muc"] = {k: v for k, v in delete_blog_category(slug="lab-ev", idempotency_key=f"sync-clean-cat-{uuid.uuid4()}", actor_id=ADMIN).items()
                              if k in ("complete", "missing_sites", "sites", "deleted")}
except Exception as exc:  # noqa
    result["loi_don_dep"] = type(exc).__name__ + ": " + str(exc)[:200]
result["sau_khi_don"] = state()
result["hang_doi_blog_sau"] = sync_queue.status()
after = result["sau_khi_don"]
result["ket_luan"] = {
    "hoi_tu_ca_ba_site": result["hoi_tu_xac_nhan"]["ca_ba_site_co_bai"] and result["hoi_tu_xac_nhan"]["cung_tieu_de_lan_2"],
    "da_don_ca_ba_site": all(not after[s]["bai_lab"] and not after[s]["danh_muc_lab"] for s in SITES),
    "hang_doi_ve_0": result["hang_doi_blog_sau"].get("pending_count") == 0 and result["hang_doi_blog_sau"].get("review_count") == 0,
}
os.makedirs(OUT, exist_ok=True)
json.dump(result, open(os.path.join(OUT, "phuc-hoi.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2, default=str)
print(json.dumps(result["ket_luan"], ensure_ascii=False))
print(result["hoi_tu_xac_nhan"], result.get("loi_don_dep"))
