"""TC-REP-01 "sửa rồi xem lan truyền" cho TaiKhoan: Q1 (authority) → TD, qua trigger, hàng đợi DongBoTaiKhoan và worker sync_accounts.

Tăng phien_ban của MỘT tài khoản giáo viên thêm 1 tại Q1 (kích hoạt trigger xếp hàng), chạy một lượt worker, đọc lại ở TD; sau đó
khôi phục (TD trước, Q1 sau, vì bản sao từ chối phiên bản lùi), chạy worker, đọc lại. Luôn khôi phục (finally). Hàng đợi tới Q7 (đang offline) có thêm mục chờ,
sẽ phát lại khi Q7 lên. Chỉ ghi số phiên bản, không đụng mật khẩu hay thông tin cá nhân.
Kết quả: docs/evidence/TC-REP-01/2026-11-27-site-that/propagation-taikhoan.json.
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
import django

django.setup()
from django.db import connections

from core.auth import account_replication as ar
from core.sites.connections import get_site_database_alias

OUT = os.path.join(ROOT, "docs", "evidence", "TC-REP-01", "2026-11-27-site-that")
ACCOUNT = "Q1-TK-000012"


def q(site, sql, params=None, write=False):
    with connections[get_site_database_alias(site)].cursor() as cursor:
        cursor.execute(sql, params or [])
        return [] if write else [tuple(r) for r in cursor.fetchall()]


def version(site):
    rows = q(site, "SELECT phien_ban FROM dbo.TaiKhoan WHERE ma_tai_khoan=%s", [ACCOUNT])
    return int(rows[0][0]) if rows else None


def queue(site="TD"):
    return q("Q1", "SELECT COUNT(DISTINCT ma_tai_khoan) FROM dbo.DongBoTaiKhoan WHERE site_dich=%s", [site])[0][0]


original = version("Q1")
result = {"run_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "tai_khoan": ACCOUNT, "phien_ban_goc": original,
          "ban_dau": {"Q1": version("Q1"), "TD": version("TD")}}
restored = False
try:
    q("Q1", "UPDATE dbo.TaiKhoan SET phien_ban = phien_ban + 1 WHERE ma_tai_khoan=%s", [ACCOUNT], write=True)
    result["sau_khi_sua_o_Q1"] = {"Q1": version("Q1"), "TD_truoc_worker": version("TD"), "hang_doi_toi_TD": queue()}
    result["worker_lan_1"] = ar.sync_accounts(limit=100)
    result["sau_worker_lan_1"] = {"Q1": version("Q1"), "TD": version("TD"), "hang_doi_toi_TD": queue()}
finally:
    # Bản sao KHÔNG chấp nhận phiên bản lùi: đưa Q1 xuống rồi để worker gửi sẽ bị AccountReplicaConflict (đã gặp ở lần chạy đầu,
    # xem propagation-taikhoan-lan-dau-ha-phien-ban-bi-tu-choi.json). Nên khôi phục bằng cách đưa TD về giá trị gốc TRƯỚC, rồi Q1.
    q("TD", "UPDATE dbo.TaiKhoan SET phien_ban = %s WHERE ma_tai_khoan=%s", [original, ACCOUNT], write=True)
    q("Q1", "UPDATE dbo.TaiKhoan SET phien_ban = %s WHERE ma_tai_khoan=%s", [original, ACCOUNT], write=True)
    result["worker_lan_2"] = ar.sync_accounts(limit=100)
    result["sau_khoi_phuc"] = {"Q1": version("Q1"), "TD": version("TD"), "hang_doi_toi_TD": queue()}
    restored = version("Q1") == original
s1, s2 = result["sau_worker_lan_1"], result["sau_khoi_phuc"]
result["ket_luan"] = {
    "truoc_worker_TD_chua_doi": result["sau_khi_sua_o_Q1"]["TD_truoc_worker"] == original,
    "lan_truyen_len_TD": s1["TD"] == original + 1 and s1["hang_doi_toi_TD"] == 0,
    "khoi_phuc_ca_hai_site": s2["Q1"] == original and s2["TD"] == original and s2["hang_doi_toi_TD"] == 0,
    "da_khoi_phuc": restored,
}
os.makedirs(OUT, exist_ok=True)
json.dump(result, open(os.path.join(OUT, "propagation-taikhoan.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2, default=str)
print(json.dumps(result["ket_luan"], ensure_ascii=False))
