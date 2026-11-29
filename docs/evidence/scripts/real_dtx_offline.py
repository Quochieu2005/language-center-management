"""TC-DTX-01, ca "đích mất kết nối" giữa Q1 và TD thật, mô phỏng từ phía Q1 (không tắt máy của chủ TD).

Tạm xóa rồi tạo lại Linked Server LS_TD của Q1 trỏ sang một cổng đóng, như máy TD tắt hoặc ZeroTier rớt khi Q1 gọi sang;
thử chuyển một học viên LAB Q1 → TD bằng 2PC ⇒ giao dịch hủy, Q1 và TD nguyên vẹn; khôi phục LS_TD về địa chỉ cũ (luôn chạy,
kể cả khi lỗi) rồi chạy lại ⇒ thành công. Đây là mô phỏng ở tầng Linked Server, không phải tắt dịch vụ SQL Server của TD.
Tự tạo một học viên LAB chưa có đăng ký ở Q1 (Q1-HV-LAB09) nếu chưa có, vì `seed_lab_data` không nạp lại khi đã còn học viên LAB. Kết quả: offline.json.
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
import pyodbc
from django.db import connections

from core.academics.common import AcademicInfrastructureUnavailable
from core.academics.transfers import create_transfer_request, decide_transfer, execute_approved_transfer
from core.sites.connections import get_site_database_alias

OUT = os.path.join(ROOT, "docs", "evidence", "TC-DTX-01", "2026-11-27-q1-td")
os.makedirs(OUT, exist_ok=True)
ADMIN = "Q1-TK-000001"
SLUG, STUDENT = "lab-q1-hv-09", "Q1-HV-LAB09"
q1 = connections[get_site_database_alias("Q1")].settings_dict


def master():
    return pyodbc.connect("DRIVER={ODBC Driver 18 for SQL Server};SERVER=%s,%s;DATABASE=master;Trusted_Connection=yes;Encrypt=yes;TrustServerCertificate=yes"
                          % (q1["HOST"], q1["PORT"]), autocommit=True).cursor()


def q(site, sql, params=None):
    with connections[get_site_database_alias(site)].cursor() as cursor:
        cursor.execute(sql, params or [])
        try:
            return [tuple(r) for r in cursor.fetchall()]
        except Exception:  # noqa
            return []


def snapshot(transfer_id):
    out = {}
    for label, site in (("nguon_Q1", "Q1"), ("dich_TD", "TD")):
        out[label] = {
            "hoc_vien": [list(r) for r in q(site, "SELECT trang_thai FROM dbo.HocVien WHERE ma_hoc_vien=%s", [STUDENT])],
            "su_kien_ho_so": [r[0] for r in q(site, "SELECT su_kien FROM dbo.LichSuChuyenCoSo WHERE ma_chuyen=%s AND site_ghi=%s ORDER BY ma_su_kien", [transfer_id, site])],
            "giao_dich": [list(r) for r in q(site, "SELECT trang_thai, buoc_cuoi FROM dbo.GiaoDichChuyenCoSo WHERE ma_chuyen=%s", [transfer_id])],
        }
    return out


m = master()
if not q("Q1", "SELECT 1 FROM dbo.HocVien WHERE ma_hoc_vien=%s", [STUDENT]):
    q("Q1", "INSERT INTO dbo.HocVien(ma_hoc_vien, slug, ma_co_so, co_so_goc, ho_ten, ngay_nhap_hoc, trang_thai) "
            "VALUES (%s, %s, 'Q1', 'Q1', N'LAB học viên 09', CONVERT(date, SYSUTCDATETIME()), 'dang_hoc')", [STUDENT, SLUG])
m.execute("SELECT data_source FROM sys.servers WHERE name='LS_TD'")
original = m.fetchone()[0]
td = connections[get_site_database_alias("TD")].settings_dict


def recreate_ls_td(datasrc):
    """Tạo lại LS_TD với địa chỉ cho trước (cùng tuỳ chọn và đăng nhập như bản gốc)."""
    m.execute("IF EXISTS (SELECT 1 FROM sys.servers WHERE name='LS_TD') EXEC sp_dropserver 'LS_TD','droplogins'")
    m.execute("EXEC sp_addlinkedserver @server='LS_TD', @srvproduct='', @provider='MSOLEDBSQL', @datasrc=?, @provstr='TrustServerCertificate=Yes'", datasrc)
    m.execute("EXEC sp_serveroption 'LS_TD','rpc out','true'")
    m.execute("EXEC sp_serveroption 'LS_TD','data access','true'")
    m.execute("EXEC sp_addlinkedsrvlogin @rmtsrvname='LS_TD', @useself='false', @locallogin=NULL, @rmtuser=?, @rmtpassword=?", td["USER"], td["PASSWORD"])

existing = q("Q1", "SELECT ma_chuyen FROM dbo.GiaoDichChuyenCoSo WHERE ma_hoc_vien=%s AND trang_thai='dang_xu_ly' AND buoc_cuoi='da_tiep_nhan'", [STUDENT])
if existing:  # lần chạy trước dừng giữa chừng: dùng lại giao dịch đã duyệt
    tid = existing[0][0]
else:
    created = create_transfer_request(source_site="Q1", student_slug=SLUG, target_site="TD", actor_id=ADMIN, remote_ip="127.0.0.1",
                                      reason="Kiểm chứng TC-DTX-01: đích mất kết nối")
    decide_transfer(source_site="Q1", transfer_id=created["transfer_id"], actor_id=ADMIN, actor_role="admin_big", actor_site=None,
                    decision="approve", reason=None)
    tid = created["transfer_id"]
before = snapshot(tid)
result = {"run_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "transfer_id": tid,
          "mo_phong": "LS_TD tạm trỏ sang cổng đóng ở máy cục bộ (không động tới máy TD)"}
try:
    recreate_ls_td("127.0.0.1,1")
    try:
        execute_approved_transfer(source_site="Q1", transfer_id=tid, actor_id=ADMIN)
        outcome = "không lỗi (sai)"
    except AcademicInfrastructureUnavailable:
        outcome = "AcademicInfrastructureUnavailable (hạ tầng chưa sẵn sàng, giữ để thử lại)"
finally:
    recreate_ls_td(original)
after_offline = snapshot(tid)
retry = execute_approved_transfer(source_site="Q1", transfer_id=tid, actor_id=ADMIN)
final = snapshot(tid)
m.execute("SELECT data_source FROM sys.servers WHERE name='LS_TD'")
restored = m.fetchone()[0] == original
result.update({
    "truoc": before, "ket_qua_khi_mat_ket_noi": outcome, "sau_khi_mat_ket_noi": after_offline,
    "ho_so_nguon_nguyen_ven": before["nguon_Q1"]["hoc_vien"] == after_offline["nguon_Q1"]["hoc_vien"] == [["dang_hoc"]],
    "dich_khong_co_ho_so_khi_loi": after_offline["dich_TD"]["hoc_vien"] == [],
    "tra_ve_khi_chay_lai": retry, "cuoi": final, "ls_td_da_khoi_phuc": restored,
})
result["ket_luan"] = bool(
    outcome.startswith("AcademicInfrastructureUnavailable") and result["ho_so_nguon_nguyen_ven"] and result["dich_khong_co_ho_so_khi_loi"]
    and retry.get("complete") and final["nguon_Q1"]["hoc_vien"] == [["da_chuyen_di"]] and final["dich_TD"]["hoc_vien"] == [["dang_hoc"]] and restored)
json.dump(result, open(os.path.join(OUT, "offline.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2, default=str)
print(json.dumps({"ket_luan": result["ket_luan"], "khi_mat_ket_noi": outcome, "ls_td_khoi_phuc": restored}, ensure_ascii=False))
