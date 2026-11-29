"""TC-DTX-01 khi TD TẮT THẬT giữa chừng (chủ máy TD dừng dịch vụ SQL Server rồi bật lại).

Kịch bản tự canh, không cần ai bấm gì ngoài việc chủ máy TD dừng và bật dịch vụ:
  1. Chuẩn bị (TD còn sống): tạo và duyệt hai giao dịch: Q1-HV-LAB06 Q1 → TD (điều phối ở nguồn, "đẩy") và Q1-HV-LAB09 TD → Q1
     (điều phối ở đích, "kéo").
  2. Chờ cổng SQL của TD đóng (chủ máy TD dừng dịch vụ). Khi TD tắt: (a) chạy qua service: service chặn ngay từ bước kiểm tra
     site đích/nguồn; (b) gọi THẲNG thủ tục 2PC (bỏ qua bước kiểm tra) để lỗi xảy ra GIỮA giao dịch phân tán khi gọi sang TD tắt thật.
     Kiểm tra Q1 không đổi.
  3. Chờ TD bật lại, kiểm tra TD không đổi, rồi chạy lại cả hai bằng service: thành công.
Kết quả: docs/evidence/TC-DTX-01/2026-11-27-q1-td/td-tat-that.json (không ghi host hay thông tin đăng nhập).
"""
import datetime
import json
import os
import socket
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
API = os.path.join(ROOT, "src", "api")
os.chdir(API)
sys.path.insert(0, API)
os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings"
os.environ["TRANSFER_2PC_LINKED_SERVERS_JSON"] = json.dumps({"Q1": {"TD": "LS_TD"}})
os.environ["TRANSFER_2PC_PULL_LINKED_SERVERS_JSON"] = json.dumps({"Q1": {"TD": "LS_TD"}})
os.environ["SITE_UNREACHABLE_COOLDOWN_SECONDS"] = "0"
import django

django.setup()
from django.db import DatabaseError, connections

from core.academics.common import AcademicError
from core.academics.transfers import create_transfer_request, decide_transfer, execute_approved_transfer
from core.sites.connections import get_site_database_alias

OUT = os.path.join(ROOT, "docs", "evidence", "TC-DTX-01", "2026-11-27-q1-td")
ADMIN = "Q1-TK-000001"
PUSH_STUDENT, PULL_STUDENT = "Q1-HV-LAB06", "Q1-HV-LAB09"
td_cfg = connections[get_site_database_alias("TD")].settings_dict
td_db = td_cfg["NAME"]


def log(message):
    print(time.strftime("%H:%M:%S"), message, flush=True)


def td_up():
    sock = socket.socket()
    sock.settimeout(3)
    try:
        sock.connect((td_cfg["HOST"], int(td_cfg["PORT"])))
        return True
    except Exception:  # noqa
        return False
    finally:
        sock.close()


def wait_for(state_up: bool, minutes: int) -> bool:
    deadline = time.time() + minutes * 60
    while time.time() < deadline:
        if td_up() == state_up:
            return True
        time.sleep(3)
    return False


def q(site, sql, params=None):
    with connections[get_site_database_alias(site)].cursor() as cursor:
        cursor.execute(sql, params or [])
        try:
            return [tuple(r) for r in cursor.fetchall()]
        except Exception:  # noqa
            return []


def state(student, tid, sites):
    out = {}
    for site in sites:
        try:
            out[site] = {
                "hoc_vien": [r[0] for r in q(site, "SELECT trang_thai FROM dbo.HocVien WHERE ma_hoc_vien=%s", [student])],
                "giao_dich": [list(r) for r in q(site, "SELECT trang_thai, buoc_cuoi FROM dbo.GiaoDichChuyenCoSo WHERE ma_chuyen=%s", [tid])],
            }
        except Exception as exc:  # noqa
            out[site] = {"khong_doc_duoc": type(exc).__name__}
    return out


def open_transfer(source, student_id, target):
    slug = q(source, "SELECT slug FROM dbo.HocVien WHERE ma_hoc_vien=%s AND ma_co_so=%s", [student_id, source])[0][0]
    existing = q(source, "SELECT ma_chuyen FROM dbo.GiaoDichChuyenCoSo WHERE ma_hoc_vien=%s AND trang_thai='dang_xu_ly' AND buoc_cuoi='da_tiep_nhan'", [student_id])
    if existing:
        return existing[0][0]
    created = create_transfer_request(source_site=source, student_slug=slug, target_site=target, actor_id=ADMIN, remote_ip="127.0.0.1",
                                      reason="Kiểm chứng TC-DTX-01: TD tắt thật giữa chừng")
    decide_transfer(source_site=source, transfer_id=created["transfer_id"], actor_id=ADMIN, actor_role="admin_big", actor_site=None,
                    decision="approve", reason=None)
    return created["transfer_id"]


def attempt_service(source, tid):
    try:
        execute_approved_transfer(source_site=source, transfer_id=tid, actor_id=ADMIN)
        return "không lỗi (sai)"
    except AcademicError as exc:
        return type(exc).__name__
    except Exception as exc:  # noqa
        return type(exc).__name__ + " (ngoài dự kiến)"


def attempt_proc(site, sql, params):
    alias = get_site_database_alias(site)
    try:
        with connections[alias].cursor() as cursor:
            cursor.execute(sql, params)
            cursor.fetchall()
        return {"loi": False}
    except DatabaseError as exc:
        text = " ".join(str(arg) for arg in exc.args)
        return {"loi": True, "ma": next((m for m in ("7399", "7303", "7438", "10060", "258", "10061", "7412", "8525", "7391", "18456") if m in text), "khac")}


result = {"run_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds")}
log("1. Chuẩn bị hai giao dịch đã duyệt (TD đang sống)...")
if not td_up():
    sys.exit("TD đang không truy cập được; cần TD sống lúc chuẩn bị.")
push_tid = open_transfer("Q1", PUSH_STUDENT, "TD")
pull_tid = open_transfer("TD", PULL_STUDENT, "Q1")
result["giao_dich"] = {"day_Q1_to_TD": push_tid, "keo_TD_to_Q1": pull_tid}
result["truoc"] = {"day": state(PUSH_STUDENT, push_tid, ("Q1", "TD")), "keo": state(PULL_STUDENT, pull_tid, ("Q1", "TD"))}
log(f"   đẩy {push_tid} (học viên {PUSH_STUDENT}), kéo {pull_tid} (học viên {PULL_STUDENT}).")
log(">>> SẴN SÀNG. Nhờ chủ máy TD DỪNG dịch vụ SQL Server (Stop-Service MSSQLSERVER -Force) NGAY BÂY GIỜ. Đang canh cổng TD...")
if not wait_for(False, 25):
    sys.exit("Quá 25 phút TD vẫn chưa tắt; dừng.")
log("2. TD đã TẮT. Thử qua service và gọi thẳng thủ tục...")
connections.close_all()
time.sleep(2)
down = {"cong_TD_dong": not td_up()}
down["service_day"] = attempt_service("Q1", push_tid)
down["service_keo"] = attempt_service("TD", pull_tid)
down["thu_tuc_day_truc_tiep"] = attempt_proc(
    "Q1", "SET NOCOUNT ON; EXEC dbo.sp_chuyen_co_so_2pc @ma_chuyen=%s, @linked_server='LS_TD', @db_dich=%s, @slug_goc='lab-q1-hv-06', @actor=%s",
    [push_tid, td_db, ADMIN])
down["thu_tuc_keo_truc_tiep"] = attempt_proc(
    "Q1", "SET NOCOUNT ON; EXEC dbo.sp_chuyen_co_so_2pc_tu_dich @ma_chuyen=%s, @linked_server='LS_TD', @db_nguon=%s, @slug_goc='lab-q1-hv-09', @actor=%s",
    [pull_tid, td_db, ADMIN])
down["q1_khi_td_tat"] = {"day": state(PUSH_STUDENT, push_tid, ("Q1",)), "keo": state(PULL_STUDENT, pull_tid, ("Q1",))}
result["khi_td_tat"] = down
log(f"   kết quả khi TD tắt: {json.dumps({k: v for k, v in down.items() if k != 'q1_khi_td_tat'}, ensure_ascii=False)}")
log(">>> Nhờ chủ máy TD BẬT lại dịch vụ SQL Server (Start-Service MSSQLSERVER). Đang canh...")
if not wait_for(True, 25):
    result["loi"] = "TD không bật lại trong 25 phút"
    json.dump(result, open(os.path.join(OUT, "td-tat-that.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2, default=str)
    sys.exit("TD chưa bật lại; đã lưu phần đã có.")
time.sleep(15)
connections.close_all()
log("3. TD đã BẬT lại. Kiểm tra nguyên vẹn rồi chạy lại...")
result["sau_khi_td_bat_lai"] = {"day": state(PUSH_STUDENT, push_tid, ("Q1", "TD")), "keo": state(PULL_STUDENT, pull_tid, ("Q1", "TD"))}
result["chay_lai"] = {}
for label, source, tid in (("day", "Q1", push_tid), ("keo", "TD", pull_tid)):
    try:
        res = execute_approved_transfer(source_site=source, transfer_id=tid, actor_id=ADMIN)
        result["chay_lai"][label] = {"complete": res.get("complete"), "mechanism": res.get("mechanism")}
    except Exception as exc:  # noqa
        result["chay_lai"][label] = {"loi": type(exc).__name__}
result["cuoi"] = {"day": state(PUSH_STUDENT, push_tid, ("Q1", "TD")), "keo": state(PULL_STUDENT, pull_tid, ("Q1", "TD"))}
b, a, f = result["truoc"], result["sau_khi_td_bat_lai"], result["cuoi"]
result["ket_luan"] = {
    "td_tat_that": down["cong_TD_dong"],
    "service_chan_khi_td_tat": down["service_day"] != "không lỗi (sai)" and down["service_keo"] != "không lỗi (sai)",
    "thu_tuc_truc_tiep_loi_giua_giao_dich": down["thu_tuc_day_truc_tiep"]["loi"] and down["thu_tuc_keo_truc_tiep"]["loi"],
    "q1_nguyen_ven_khi_td_tat": down["q1_khi_td_tat"]["day"]["Q1"]["hoc_vien"] == b["day"]["Q1"]["hoc_vien"] == ["dang_hoc"],
    "td_nguyen_ven_sau_khi_bat_lai": a["keo"]["TD"]["hoc_vien"] == b["keo"]["TD"]["hoc_vien"] == ["dang_hoc"] and a["keo"]["TD"]["giao_dich"] == [["dang_xu_ly", "da_tiep_nhan"]],
    "chay_lai_thanh_cong": all(v.get("complete") for v in result["chay_lai"].values()),
    "ket_qua_cuoi_dung": f["day"]["Q1"]["hoc_vien"] == ["da_chuyen_di"] and f["day"]["TD"]["hoc_vien"] == ["dang_hoc"]
                          and f["keo"]["TD"]["hoc_vien"] == ["da_chuyen_di"] and f["keo"]["Q1"]["hoc_vien"] == ["dang_hoc"],
}
json.dump(result, open(os.path.join(OUT, "td-tat-that.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2, default=str)
log("XONG: " + json.dumps(result["ket_luan"], ensure_ascii=False))
