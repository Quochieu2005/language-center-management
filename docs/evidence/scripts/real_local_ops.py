"""Four LOCAL business functions on a REAL site (default Q1): course enrollment, class assignment, tuition payment, grades.

Everything runs inside ONE database transaction that is rolled back at the end, so no business data is kept. The script
creates its own tagged fixtures (classes LABL*, students LABL*), then drives the project's own services:
  A. register_student_to_class            (đăng ký khóa học)
  B. assign_enrollment_to_class           (xếp lớp)
  C. installment plans 3/6/9/12, SePay settlement, counter receipt, refund   (đóng học phí)
  D. upsert_enrollment_grade / history    (quản lý điểm)
Only external things are replaced: the SePay HTTP lookup (no network), the receipt e-mail, and throw-away SePay keys that
exist only in this process. Usage: python docs/evidence/scripts/real_local_ops.py [SITE] [RUN_FOLDER]
"""
import datetime
import json
import os
import sys
import uuid
from decimal import Decimal

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
API = os.path.join(ROOT, "src", "api")
os.chdir(API)
sys.path.insert(0, API)
os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings"
import django

django.setup()
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from django.db import connections, transaction
from django.test.utils import override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from core.academics import grades, sepay, tuition, tuition_installments as ti
from core.academics.common import AcademicConflict, AcademicError, AcademicForbidden, AcademicNotFound
from core.classes import services as classes
from core.sites.connections import get_site_database_alias

SITE = sys.argv[1].upper() if len(sys.argv) > 1 else "Q1"
RUN = sys.argv[2] if len(sys.argv) > 2 else "2026-12-16-q1"
OUT = os.path.join(ROOT, "docs", "evidence", "NGHIEP-VU-LOCAL", RUN)
os.makedirs(OUT, exist_ok=True)
alias = get_site_database_alias(SITE)

GROUPS = []


def group(name):
    GROUPS.append({"name": name, "checks": []})
    print("\n==", name)


def check(name, cond, detail=""):
    GROUPS[-1]["checks"].append({"name": name, "ok": bool(cond), "detail": "" if cond else str(detail)})
    print("  " + ("ĐẠT " if cond else "LỖI "), name, ("-> " + str(detail)) if (detail and not cond) else "")


def q(sql, *params):
    with connections[alias].cursor() as c:
        c.execute(sql, list(params))
        return c.fetchall() if c.description else None


def one(sql, *params):
    return q(sql, *params)[0]


def error_of(fn):
    """Return the exception raised by fn (any type) or None."""
    try:
        fn()
    except Exception as exc:  # noqa: BLE001 - the point is to observe what the service refuses
        return exc
    return None


def refused(fn, *kinds):
    exc = error_of(fn)
    return exc is not None and (not kinds or isinstance(exc, kinds)), (type(exc).__name__ + ": " + str(exc)[:110]) if exc else "không báo lỗi"


def count(sql, *params):
    return int(one(sql, *params)[0])


# ----------------------------------------------------------------------------- fixtures
row = one("SELECT TOP 1 ma_khoa_hoc, ma_giao_vien, ma_phong FROM dbo.LopHoc WHERE trang_thai IN ('sap_mo','dang_hoc') ORDER BY ma_lop")
COURSE, TEACHER, ROOM = row
OTHER_COURSE = q("SELECT TOP 1 ma_khoa_hoc FROM dbo.KhoaHoc WHERE ma_khoa_hoc <> %s", COURSE)
OTHER_COURSE = OTHER_COURSE[0][0] if OTHER_COURSE else None
ACCOUNT = one("SELECT TOP 1 ma_tai_khoan FROM dbo.TaiKhoan ORDER BY ma_tai_khoan")[0]
CASHIER = q("SELECT TOP 1 ma_nhan_vien, ma_tai_khoan FROM dbo.NhanVien WHERE ma_co_so=%s AND chuc_vu='ke_toan' AND trang_thai='dang_lam'", SITE)
SERVER, DBNAME = one("SELECT @@SERVERNAME, DB_NAME()")


def new_class(tag, capacity, course=None, status="sap_mo"):
    code = f"{SITE}-LH-{tag}"
    q("INSERT dbo.LopHoc(ma_lop, ma_co_so, ma_khoa_hoc, ma_giao_vien, ma_phong, ten_lop, si_so_toi_da, si_so_hien_tai, "
      "ngay_khai_giang, ngay_ket_thuc, lich_hoc, gio_bat_dau, gio_ket_thuc, trang_thai) "
      "VALUES (%s, %s, %s, %s, %s, %s, %s, 0, DATEADD(DAY, 7, CONVERT(date, SYSUTCDATETIME())), "
      "DATEADD(DAY, 97, CONVERT(date, SYSUTCDATETIME())), N'T2-T4', '18:00', '20:00', %s)",
      code, SITE, course or COURSE, TEACHER, ROOM, "Lớp thử " + tag, capacity, status)
    return code


def new_student(tag, status="dang_hoc"):
    sid = f"{SITE}-HV-{tag}"
    q("INSERT dbo.HocVien(ma_hoc_vien, slug, ma_co_so, co_so_goc, ho_ten, ngay_nhap_hoc, trang_thai) "
      "VALUES (%s, %s, %s, %s, %s, CONVERT(date, SYSUTCDATETIME()), %s)",
      sid, f"lab-{SITE.lower()}-{tag.lower()}", SITE, SITE, f"Học viên thử {tag}", status)
    return sid


def register(student, class_id):
    return classes.register_student_to_class(site_code=SITE, student_id=student, class_id=class_id, actor_id=None, remote_ip="127.0.0.1")


def class_state(class_id):
    stored, cap = one("SELECT si_so_hien_tai, si_so_toi_da FROM dbo.LopHoc WHERE ma_lop=%s", class_id)
    enrolled = count("SELECT COUNT(*) FROM dbo.DangKy WHERE ma_lop=%s AND trang_thai IN ('da_dang_ky','dang_hoc')", class_id)
    fees = count("SELECT COUNT(*) FROM dbo.HocPhi hp JOIN dbo.DangKy d ON d.ma_dang_ky=hp.ma_dang_ky AND d.ma_co_so=hp.ma_co_so WHERE d.ma_lop=%s", class_id)
    return {"stored": int(stored), "capacity": int(cap), "enrolled": enrolled, "fees": fees, "consistent": int(stored) == enrolled == fees}


client = APIClient()
mail = MagicMock()
settings_ctx = override_settings(SEPAY_ENABLED=True, SEPAY_MERCHANT_ID="TESTMERCHANT", SEPAY_SECRET_KEY="test-secret-key",
                                 SEPAY_IPN_SECRET_KEY="test-ipn-key", SEPAY_ENV="sandbox", ALLOWED_HOSTS=["testserver"],
                                 SEPAY_PAYMENT_TTL_SECONDS=900)


def ipn(reference, amount, key="test-ipn-key", notification="ORDER_PAID"):
    body = {"notification_type": notification, "order": {"order_invoice_number": reference, "order_amount": str(amount), "order_currency": "VND"},
            "transaction": {"transaction_status": "APPROVED", "transaction_id": "T" + uuid.uuid4().hex[:10], "transaction_date": "2026-12-16 10:00:00"}}
    headers = {"HTTP_X_SECRET_KEY": key} if key is not None else {}
    return client.post("/api/v1/webhooks/sepay/", body, format="json", **headers)


def tuition_state(tuition_id):
    hp = one("SELECT so_tien_phai_dong-giam_gia, so_tien_da_dong, trang_thai FROM dbo.HocPhi WHERE ma_hoc_phi=%s", tuition_id)
    ds = q("SELECT so_thu_tu, so_tien_phai_dong, so_tien_da_dong, trang_thai FROM dbo.DotHocPhi WHERE ma_hoc_phi=%s ORDER BY so_thu_tu", tuition_id)
    pt = one("SELECT COUNT(*), COALESCE(SUM(CASE WHEN loai='thu' THEN so_tien ELSE -so_tien END),0) FROM dbo.PhieuThu WHERE ma_hoc_phi=%s", tuition_id)
    return {"net": int(hp[0]), "paid": int(hp[1]), "status": hp[2], "inst": [(int(a), int(b), int(c), d) for a, b, c, d in ds],
            "receipts": int(pt[0]), "receipt_sum": int(pt[1])}


def consistent(s, label):
    sum_due, sum_paid = sum(i[1] for i in s["inst"]), sum(i[2] for i in s["inst"])
    check(f"{label}: tổng các kỳ = học phí; đã thu các kỳ = HocPhi = tổng phiếu thu", sum_due == s["net"] and sum_paid == s["paid"] == s["receipt_sum"], s)
    filled = [i[2] for i in s["inst"]]
    ok = all(not (filled[k] < s["inst"][k][1] and any(filled[j] > 0 for j in range(k + 1, len(filled)))) for k in range(len(filled)))
    check(f"{label}: tiền trừ dần vào kỳ sớm nhất trước", ok, filled)


with settings_ctx, patch.object(sepay, "send_tuition_invoice_email", mail), patch.object(sepay, "fetch_order", return_value=None), \
        transaction.atomic(using=alias):
    before = (count("SELECT COUNT(*) FROM dbo.LopHoc"), count("SELECT COUNT(*) FROM dbo.HocVien"), count("SELECT COUNT(*) FROM dbo.DangKy"),
              count("SELECT COUNT(*) FROM dbo.HocPhi"), count("SELECT COUNT(*) FROM dbo.PhieuThu"), count("SELECT COUNT(*) FROM dbo.Diem"),
              count("SELECT COUNT(*) FROM dbo.YeuCauThanhToan"))
    L1, L2 = new_class("LABL1", 2), new_class("LABL2", 1)
    A, B, C, D = new_student("LABL01"), new_student("LABL02"), new_student("LABL03"), new_student("LABL04", "da_chuyen_di")

    # ---------------------------------------------------------------- A. đăng ký khóa học
    group("A. Đăng ký khóa học (register_student_to_class)")
    ra = register(A, L1)
    check("đăng ký thành công: trạng thái da_dang_ky, còn 1 chỗ", ra["created"] and ra["enrollment_status"] == "da_dang_ky" and ra["remaining_seats"] == 1, ra)
    check("tự tạo đúng 1 dòng HocPhi chưa đóng và 1 kỳ đóng (một lần)", count("SELECT COUNT(*) FROM dbo.HocPhi WHERE ma_dang_ky=%s AND so_tien_da_dong=0", ra["enrollment_id"]) == 1
          and count("SELECT COUNT(*) FROM dbo.DotHocPhi WHERE ma_hoc_phi=%s", ra["tuition_id"]) == 1)
    dup = register(A, L1)
    check("gửi lại đúng đăng ký cũ: trả lại bản cũ (created=False), không tạo thêm DangKy/HocPhi",
          dup["created"] is False and dup["enrollment_id"] == ra["enrollment_id"] and
          count("SELECT COUNT(*) FROM dbo.DangKy WHERE ma_hoc_vien=%s AND ma_lop=%s", A, L1) == 1 and
          count("SELECT COUNT(*) FROM dbo.HocPhi WHERE ma_dang_ky=%s", ra["enrollment_id"]) == 1, dup)
    rb = register(B, L1)
    check("học viên thứ hai vào đúng chỗ cuối: còn 0 chỗ", rb["remaining_seats"] == 0, rb)
    ok, why = refused(lambda: register(C, L1), classes.ClassConflict)
    check("lớp đã đủ sĩ số: học viên thứ ba bị từ chối", ok, why)
    check("bị từ chối không để lại DangKy/HocPhi dở dang", count("SELECT COUNT(*) FROM dbo.DangKy WHERE ma_hoc_vien=%s", C) == 0, "")
    st = class_state(L1)
    check("sĩ số lớp = số đăng ký = số học phí, không vượt sức chứa", st["consistent"] and st["stored"] <= st["capacity"], st)
    ok, why = refused(lambda: register(D, L1), classes.ClassConflict)
    check("học viên đã chuyển đi (không còn đang học): bị từ chối", ok, why)
    ok, why = refused(lambda: register(A, f"{SITE}-LH-KHONGCO"), classes.ClassNotFound)
    check("lớp không tồn tại: báo không tìm thấy", ok, why)

    # ---------------------------------------------------------------- B. xếp lớp
    group("B. Xếp lớp (assign_enrollment_to_class)")
    move = classes.assign_enrollment_to_class(site_code=SITE, enrollment_id=ra["enrollment_id"], target_class_id=L2, actor_id=ACCOUNT, remote_ip="127.0.0.1")
    s1, s2 = class_state(L1), class_state(L2)
    check("chuyển đăng ký của A từ lớp 1 sang lớp 2: sĩ số lớp 1 giảm, lớp 2 tăng", s1["stored"] == 1 and s2["stored"] == 1, (s1, s2))
    check("DangKy đổi sang lớp mới, vẫn đúng 1 HocPhi (không nhân đôi)", one("SELECT ma_lop FROM dbo.DangKy WHERE ma_dang_ky=%s", ra["enrollment_id"])[0] == L2
          and count("SELECT COUNT(*) FROM dbo.HocPhi WHERE ma_dang_ky=%s", ra["enrollment_id"]) == 1)
    check("hai lớp đều nhất quán (sĩ số = đăng ký = học phí)", s1["consistent"] and s2["consistent"], (s1, s2))
    ok, why = refused(lambda: classes.assign_enrollment_to_class(site_code=SITE, enrollment_id=rb["enrollment_id"], target_class_id=L2, actor_id=ACCOUNT, remote_ip="x"), classes.ClassConflict)
    check("xếp vào lớp đích đã đủ sĩ số: bị từ chối", ok, why)
    check("bị từ chối không làm đổi sĩ số hai lớp", (class_state(L1)["stored"], class_state(L2)["stored"]) == (1, 1))
    if OTHER_COURSE:
        L3 = new_class("LABL3", 5, course=OTHER_COURSE)
        ok, why = refused(lambda: classes.assign_enrollment_to_class(site_code=SITE, enrollment_id=rb["enrollment_id"], target_class_id=L3, actor_id=ACCOUNT, remote_ip="x"), classes.ClassInvalid)
        check("xếp sang lớp của khóa học khác: bị từ chối", ok, why)
    else:
        print("  (bỏ qua: Q1 chỉ có một khóa học)")
    ok, why = refused(lambda: classes.assign_enrollment_to_class(site_code=SITE, enrollment_id=f"{SITE}-DK-KHONGCO", target_class_id=L2, actor_id=ACCOUNT, remote_ip="x"), classes.ClassNotFound)
    check("đăng ký không tồn tại: báo không tìm thấy", ok, why)

    # ---------------------------------------------------------------- D. quản lý điểm (trước khi học phí dùng lại dữ liệu)
    group("D. Quản lý điểm (upsert_enrollment_grade, lịch sử)")
    enr_b = rb["enrollment_id"]

    def put(grade_type, score, teacher=TEACHER, enrollment=enr_b):
        return grades.upsert_enrollment_grade(site_code=SITE, teacher_id=teacher, actor_id=ACCOUNT, enrollment_id=enrollment,
                                              grade_type=grade_type, score=score, remote_ip="127.0.0.1")
    g = put("giua_ky", Decimal("7.5"))
    check("nhập điểm giữa kỳ 7,5 thành công", str(g["score"]) == "7.5" and count("SELECT COUNT(*) FROM dbo.Diem WHERE ma_dang_ky=%s", enr_b) == 1, g)
    put("giua_ky", Decimal("8.0"))
    check("sửa điểm cùng loại: vẫn đúng 1 dòng điểm (duy nhất theo đăng ký và loại)", count("SELECT COUNT(*) FROM dbo.Diem WHERE ma_dang_ky=%s AND loai_diem='giua_ky'", enr_b) == 1)
    hist = grades.list_grade_history(site_code=SITE, teacher_id=TEACHER, enrollment_id=enr_b)
    ev = " ".join(str(r["before_json"]) + str(r["after_json"]) for r in hist["results"])
    check("có lịch sử sửa điểm: ghi giá trị cũ 7.5 và mới 8.0", hist["count"] >= 2 and "7.5" in ev and "8.0" in ev, (hist["count"], ev[:160]))
    put("cuoi_ky", Decimal("9"))
    check("loại điểm khác được thêm riêng (2 dòng điểm)", count("SELECT COUNT(*) FROM dbo.Diem WHERE ma_dang_ky=%s", enr_b) == 2)
    for label, kind, value in (("điểm 10,5 (ngoài thang 0–10)", "giua_ky", Decimal("10.5")), ("điểm âm", "giua_ky", Decimal("-1")), ("loại điểm lạ", "abc", Decimal("5"))):
        ok, why = refused(lambda kind=kind, value=value: put(kind, value))
        check(f"{label}: bị từ chối", ok, why)
    check("điểm giữa kỳ vẫn là 8.0 sau các lần từ chối", str(one("SELECT diem_so FROM dbo.Diem WHERE ma_dang_ky=%s AND loai_diem='giua_ky'", enr_b)[0]).rstrip("0").rstrip(".") in ("8", "8.0") or float(one("SELECT diem_so FROM dbo.Diem WHERE ma_dang_ky=%s AND loai_diem='giua_ky'", enr_b)[0]) == 8.0)
    ok, why = refused(lambda: put("giua_ky", Decimal("5"), teacher=f"{SITE}-GV-KHONGCO"), AcademicNotFound)
    check("giáo viên không được phân công lớp này: bị từ chối (không tìm thấy)", ok, why)
    exc = error_of(lambda: classes.assign_enrollment_to_class(site_code=SITE, enrollment_id=enr_b, target_class_id=L2, actor_id=ACCOUNT, remote_ip="x"))
    check("đăng ký đã có điểm thì không đổi lớp được (giữ lịch sử)", isinstance(exc, classes.ClassConflict) and "điểm" in str(exc), exc)

    # ---------------------------------------------------------------- C. đóng học phí
    group("C. Đóng học phí (kế hoạch 3/6/9/12 tháng, SePay, quầy, hoàn tiền)")
    TID, TOTAL = ra["tuition_id"], 12_345_679
    q("UPDATE dbo.HocPhi SET so_tien_phai_dong=%s, giam_gia=0 WHERE ma_hoc_phi=%s", TOTAL, TID)
    user = SimpleNamespace(site_code=SITE, profile_id=A, account_id=ACCOUNT)
    first_due = timezone.localdate() + datetime.timedelta(days=5)

    def pay(option, expect, via="ipn", expired=False):
        r = sepay.create_student_payment(user=user, tuition_id=TID, option=option, idempotency_key=str(uuid.uuid4()))
        check(f"  số tiền '{option}' = {expect:,}", r["amount"] == expect, r["amount"])
        if expired:
            q("UPDATE dbo.YeuCauThanhToan SET tao_luc_utc = DATEADD(HOUR,-1,SYSUTCDATETIME()), het_han_utc = DATEADD(MINUTE,-5,SYSUTCDATETIME()) WHERE ma_yeu_cau=%s", r["attempt_id"])
        before_n = count("SELECT COUNT(*) FROM dbo.PhieuThu WHERE ma_hoc_phi=%s", TID)
        if via == "ipn":
            check("  IPN đúng khóa -> 200", ipn(r["payment_code"], r["amount"]).status_code == 200)
        else:
            order = {"order_status": "CAPTURED", "order_invoice_number": r["payment_code"], "order_amount": str(r["amount"]), "order_currency": "VND", "order_id": "O1"}
            with patch.object(sepay, "fetch_order", return_value=order):
                sepay.get_student_payment(user=user, attempt_id=r["attempt_id"])
        label = {"ipn": "thông báo IPN", "order": "tra cứu đơn SePay"}[via] + (", yêu cầu đã hết hạn" if expired else "")
        check(f"  '{option}' qua {label}: ghi đúng 1 phiếu thu", count("SELECT COUNT(*) FROM dbo.PhieuThu WHERE ma_hoc_phi=%s", TID) == before_n + 1)
        return r

    for n in (3, 6, 9, 12):
        print(f"\n  -- chia {n} tháng (học phí {TOTAL:,})")
        sid = transaction.savepoint(using=alias)
        plan = ti.set_tuition_installment_plan(site_code=SITE, tuition_id=TID, payment_mode="monthly", installment_count=n, first_due_date=first_due, actor_id=ACCOUNT, remote_ip="x")
        amounts = [i["amount_due"] for i in plan["installments"]]
        reg = TOTAL // n
        check(f"[{n} tháng] đúng {n} kỳ, chia đều, phần dư vào kỳ cuối; tổng bằng học phí", amounts == [reg] * (n - 1) + [TOTAL - reg * (n - 1)] and sum(amounts) == TOTAL, amounts)
        check(f"[{n} tháng] hạn đóng cách nhau đúng 1 tháng", [i["due_date"] for i in plan["installments"]] == [ti.add_calendar_months(first_due, k) for k in range(n)])
        check(f"[{n} tháng] đặt lại đúng kế hoạch cũ: không đổi (idempotent)", ti.set_tuition_installment_plan(site_code=SITE, tuition_id=TID, payment_mode="monthly", installment_count=n, first_due_date=first_due, actor_id=ACCOUNT, remote_ip="x")["installments"] == plan["installments"])
        opts = sepay.payment_options(TOTAL, [(i["installment_id"], i["amount_due"], 0) for i in plan["installments"]])
        check(f"[{n} tháng] ba lựa chọn: kỳ tiếp theo / một nửa / toàn bộ", opts == {"next_installment": amounts[0], "half": (TOTAL + 1) // 2, "full": TOTAL}, opts)
        r1 = pay("next_installment", amounts[0], via="order" if n == 6 else "ipn", expired=(n == 9))
        s = tuition_state(TID)
        check(f"[{n} tháng] kỳ 1 'da_dong', các kỳ sau chưa đóng", s["inst"][0][3] == "da_dong" and all(i[2] == 0 for i in s["inst"][1:]))
        consistent(s, f"[{n} tháng] sau kỳ 1")
        replay = ipn(r1["payment_code"], r1["amount"])
        check(f"[{n} tháng] IPN lặp: không ghi thêm phiếu", replay.status_code == 200 and tuition_state(TID)["receipts"] == 1)
        bal = TOTAL - amounts[0]
        pay("half", (bal + 1) // 2)
        consistent(tuition_state(TID), f"[{n} tháng] sau 'một nửa'")
        check(f"[{n} tháng] đổi kế hoạch sau khi đã đóng tiền: bị từ chối", error_of(lambda: ti.set_tuition_installment_plan(site_code=SITE, tuition_id=TID, payment_mode="full", installment_count=None, first_due_date=first_due, actor_id=ACCOUNT, remote_ip="x")) is not None)
        s = tuition_state(TID)
        pay("full", s["net"] - s["paid"])
        s = tuition_state(TID)
        consistent(s, f"[{n} tháng] sau 'toàn bộ'")
        check(f"[{n} tháng] học phí và mọi kỳ 'da_dong'", s["status"] == "da_dong" and all(i[3] == "da_dong" for i in s["inst"]) and s["paid"] == TOTAL, s["status"])
        check(f"[{n} tháng] đã đóng đủ: không tạo thêm yêu cầu", error_of(lambda: sepay.create_student_payment(user=user, tuition_id=TID, option="full", idempotency_key=str(uuid.uuid4()))) is not None)
        check(f"[{n} tháng] gửi biên nhận email mỗi lần thu (3 lần)", mail.call_count == 3, mail.call_count)
        mail.reset_mock()
        transaction.savepoint_rollback(sid, using=alias)

    print("\n  -- tình huống lỗi và bảo mật (3 tháng)")
    sid = transaction.savepoint(using=alias)
    plan = ti.set_tuition_installment_plan(site_code=SITE, tuition_id=TID, payment_mode="monthly", installment_count=3, first_due_date=first_due, actor_id=ACCOUNT, remote_ip="x")
    key = str(uuid.uuid4())
    a1 = sepay.create_student_payment(user=user, tuition_id=TID, option="next_installment", idempotency_key=key)
    a2 = sepay.create_student_payment(user=user, tuition_id=TID, option="next_installment", idempotency_key=key)
    check("gửi lại cùng Idempotency-Key: trả đúng yêu cầu cũ", a1["attempt_id"] == a2["attempt_id"])
    check("khóa khác khi còn yêu cầu chưa hết hạn: bị từ chối", error_of(lambda: sepay.create_student_payment(user=user, tuition_id=TID, option="half", idempotency_key=str(uuid.uuid4()))) is not None)
    check("IPN sai khóa X-Secret-Key: 401", ipn(a1["payment_code"], a1["amount"], key="sai").status_code == 401)
    check("IPN thiếu X-Secret-Key: 401", ipn(a1["payment_code"], a1["amount"], key=None).status_code == 401)
    check("thiếu/sai khóa không ghi gì", tuition_state(TID)["receipts"] == 0)
    check("IPN mã tham chiếu lạ: bỏ qua, không lỗi", ipn("TTQ1ZZZZZZZZZZZZ", 1000).status_code == 200 and tuition_state(TID)["receipts"] == 0)
    check("IPN loại khác ORDER_PAID: bỏ qua", ipn(a1["payment_code"], a1["amount"], notification="ORDER_CANCELLED").status_code == 200 and tuition_state(TID)["receipts"] == 0)
    ipn(a1["payment_code"], a1["amount"] + 1)
    status = one("SELECT trang_thai FROM dbo.YeuCauThanhToan WHERE ma_yeu_cau=%s", a1["attempt_id"])[0]
    check("IPN sai số tiền: chuyển can_doi_soat, KHÔNG tạo phiếu thu", status == "can_doi_soat" and tuition_state(TID)["receipts"] == 0, status)
    check("đang chờ đối soát: chặn tạo yêu cầu mới", error_of(lambda: sepay.create_student_payment(user=user, tuition_id=TID, option="next_installment", idempotency_key=str(uuid.uuid4()))) is not None)
    check("học viên khác không thanh toán được khoản này", error_of(lambda: sepay.create_student_payment(user=SimpleNamespace(site_code=SITE, profile_id=B, account_id=ACCOUNT), tuition_id=TID, option="full", idempotency_key=str(uuid.uuid4()))) is not None)
    transaction.savepoint_rollback(sid, using=alias)

    print("\n  -- thu tại quầy và hoàn tiền")
    if not CASHIER:
        print("  (bỏ qua: cơ sở không có Kế toán & Lễ tân đang làm việc)")
    else:
        emp, emp_account = CASHIER[0]
        sid = transaction.savepoint(using=alias)
        q("UPDATE dbo.HocPhi SET so_tien_phai_dong=%s WHERE ma_hoc_phi=%s", 6_000_000, TID)
        ti.set_tuition_installment_plan(site_code=SITE, tuition_id=TID, payment_mode="monthly", installment_count=6, first_due_date=first_due, actor_id=ACCOUNT, remote_ip="x")

        def collect(amount):
            return tuition.collect_tuition(site_code=SITE, tuition_id=TID, actor_id=emp_account, employee_id=emp, role="ke_toan",
                                           idempotency_key="T" + uuid.uuid4().hex[:10], amount=amount, payment_method="chuyen_khoan", note=None, remote_ip="x")

        def refund(receipt, amount, key=None, role="ke_toan"):
            return tuition.refund_tuition(site_code=SITE, tuition_id=TID, receipt_id=receipt, actor_id=emp_account, employee_id=emp, role=role,
                                          idempotency_key=key or str(uuid.uuid4()), amount=amount, payment_method="chuyen_khoan", reason="Thử hoàn tiền", remote_ip="x")
        r1 = collect(2_500_000)
        s = tuition_state(TID)
        check("thu quầy 2.500.000 (chuyển khoản): kỳ 1, 2 đủ, kỳ 3 một phần", [i[3] for i in s["inst"][:3]] == ["da_dong", "da_dong", "dong_mot_phan"] and s["paid"] == 2_500_000, s["inst"][:3])
        receipt = r1.get("receipt_id") or r1.get("ma_phieu") or r1.get("id")
        opts = sepay.payment_options(s["net"] - s["paid"], [(str(i[0]), i[1], i[2]) for i in s["inst"]])
        check("kỳ tiếp theo online = phần còn lại của kỳ 3", opts["next_installment"] == s["inst"][2][1] - s["inst"][2][2], opts)
        key = str(uuid.uuid4())
        refund(receipt, 600_000, key)
        s = tuition_state(TID)
        check("hoàn 600.000: đã thu còn 1.900.000, trừ từ kỳ mới nhất đã đóng trước", s["paid"] == 1_900_000 and [i[3] for i in s["inst"][:3]] == ["da_dong", "dong_mot_phan", "chua_dong"], s["inst"][:3])
        check("gửi lại cùng khóa và nội dung: không hoàn thêm", (refund(receipt, 600_000, key), tuition_state(TID) == s)[1])
        check("cùng khóa nhưng số tiền khác: bị từ chối", error_of(lambda: refund(receipt, 1_000, key)) is not None)
        check("hoàn vượt số có thể hoàn: bị từ chối", error_of(lambda: refund(receipt, 1_900_001)) is not None)
        check("vai trò khác (Tư vấn) hoàn tiền: bị từ chối", isinstance(error_of(lambda: refund(receipt, 1, role="tu_van")), AcademicForbidden))
        refund(receipt, 1_900_000)
        s = tuition_state(TID)
        check("hoàn nốt: đã thu = 0 và mọi kỳ 'chua_dong'", s["paid"] == 0 and all(i[3] == "chua_dong" for i in s["inst"]))
        check("phiếu thu gốc giữ nguyên, có 2 phiếu hoàn tham chiếu nó", count("SELECT COUNT(*) FROM dbo.PhieuThu WHERE ma_hoc_phi=%s AND loai='thu'", TID) == 1
              and count("SELECT COUNT(*) FROM dbo.PhieuThu WHERE ma_hoc_phi=%s AND loai='hoan' AND ma_phieu_goc=%s", TID, receipt) == 2)
        transaction.savepoint_rollback(sid, using=alias)

    transaction.set_rollback(True, using=alias)

group("E. Sau khi hủy giao dịch thử")
after = (count("SELECT COUNT(*) FROM dbo.LopHoc"), count("SELECT COUNT(*) FROM dbo.HocVien"), count("SELECT COUNT(*) FROM dbo.DangKy"),
         count("SELECT COUNT(*) FROM dbo.HocPhi"), count("SELECT COUNT(*) FROM dbo.PhieuThu"), count("SELECT COUNT(*) FROM dbo.Diem"),
         count("SELECT COUNT(*) FROM dbo.YeuCauThanhToan"))
check("số dòng LopHoc, HocVien, DangKy, HocPhi, PhieuThu, Diem, YeuCauThanhToan trở về đúng như trước khi thử", before == after, (before, after))

total = sum(len(g["checks"]) for g in GROUPS)
passed = sum(1 for g in GROUPS for c in g["checks"] if c["ok"])
result = {
    "run_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
    "environment": {"site": SITE, "instance": SERVER, "database": DBNAME,
                    "note": "Site thật theo cấu hình; gọi trực tiếp các service của source; toàn bộ nằm trong một giao dịch rồi hủy, không lưu dữ liệu. Giả lập: cổng SePay (không gọi mạng), email, khóa SePay thử chỉ có trong tiến trình."},
    "total": total, "passed": passed, "verdict": passed == total, "groups": GROUPS,
}
json.dump(result, open(os.path.join(OUT, "results.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print(f"\nTỔNG: {passed}/{total} đạt")
for g in GROUPS:
    for c in g["checks"]:
        if not c["ok"]:
            print("LỖI:", g["name"], "|", c["name"], "|", c["detail"][:200])
