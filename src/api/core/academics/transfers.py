"""Two-step transfer requests and resumable source/destination coordination."""

import re
from typing import Any

from django.conf import settings
from django.db import DatabaseError, connections, transaction
from django.utils import timezone

from core.academics.common import (
    AcademicConflict,
    AcademicForbidden,
    AcademicInfrastructureUnavailable,
    AcademicInvalid,
    AcademicNotFound,
    AcademicSiteUnavailable,
    acquire_record_lock,
    active_site_state,
    append_audit,
    next_id,
    require_active_site,
    translate_database_errors,
)
from core.notifications.publisher import publish_notification
from core.sites.connections import get_site_database_alias
from core.sites.fanout import read_sites_concurrently
from core.slug_utils import make_slug
from core.students.slugging import available_student_slug


def _rows(cursor) -> list[dict[str, Any]]:
    columns = [column[0] for column in cursor.description]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]


def _append_event(
    cursor, *, site_code: str, transfer_id: str, student_id: str,
    source_site: str, target_site: str, event: str, actor_id: str | None,
    detail: str | None = None,
) -> None:
    cursor.execute(
        """
        SELECT TOP (1) 1 FROM dbo.LichSuChuyenCoSo WITH (UPDLOCK, HOLDLOCK)
        WHERE ma_chuyen = %s AND site_ghi = %s AND su_kien = %s
        """,
        [transfer_id, site_code, event],
    )
    if cursor.fetchone() is not None:
        return
    event_id = next_id(cursor, site_code, "transfer_event")
    cursor.execute(
        """
        INSERT INTO dbo.LichSuChuyenCoSo
            (ma_su_kien, ma_chuyen, ma_hoc_vien, co_so_nguon, co_so_dich,
             site_ghi, su_kien, ma_tai_khoan_thuc_hien, chi_tiet)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        [event_id, transfer_id, student_id, source_site, target_site,
         site_code, event, actor_id, (detail or "")[:1000] or None],
    )


def _audit_transfer(
    cursor, *, site_code: str, actor_id: str | None, action: str,
    transfer_id: str, before: dict | None = None, after: dict | None = None,
) -> None:
    append_audit(
        cursor, site_code=site_code, actor_id=actor_id, action=action,
        table_name="GiaoDichChuyenCoSo", record_id=transfer_id,
        before=before, after=after,
    )


def _active_destination(source_site: str, target_site: str) -> None:
    target = str(target_site or "").strip().upper()
    if target == source_site:
        raise AcademicInvalid("Cơ sở đích phải khác cơ sở nguồn.")
    available, _missing = active_site_state()
    if target not in available:
        raise AcademicSiteUnavailable


@translate_database_errors
def create_transfer_request(
    *, source_site: str, student_slug: str, target_site: str,
    actor_id: str, remote_ip: str, reason: str,
) -> dict[str, Any]:
    source_site = str(source_site).strip().upper()
    target_site = str(target_site).strip().upper()
    require_active_site(source_site)
    _active_destination(source_site, target_site)
    alias = get_site_database_alias(source_site)
    with transaction.atomic(using=alias):
        with connections[alias].cursor() as cursor:
            cursor.execute(
                "SELECT ma_hoc_vien, ma_co_so, trang_thai, ho_ten "
                "FROM dbo.HocVien WITH (UPDLOCK, HOLDLOCK) WHERE slug = %s AND ma_co_so = %s",
                [student_slug, source_site],
            )
            student = cursor.fetchone()
            if student is None:
                raise AcademicNotFound
            student_id = str(student[0])
            if str(student[2]).lower() != "dang_hoc":
                raise AcademicConflict("Chỉ học viên đang học tại cơ sở nguồn mới được đề nghị chuyển.")
            acquire_record_lock(cursor, f"student-transfer:{source_site}:{student_id}")
            cursor.execute(
                """
                SELECT TOP (1) 1
                FROM dbo.DangKy AS d
                INNER JOIN dbo.HocPhi AS hp
                    ON hp.ma_dang_ky = d.ma_dang_ky AND hp.ma_co_so = d.ma_co_so
                WHERE d.ma_co_so = %s AND d.ma_hoc_vien = %s
                  AND d.trang_thai IN ('da_dang_ky', 'dang_hoc')
                  AND hp.so_tien_phai_dong - hp.giam_gia - hp.so_tien_da_dong > 0
                """,
                [source_site, student_id],
            )
            if cursor.fetchone() is not None:
                raise AcademicConflict("Học viên còn công nợ học phí tại cơ sở nguồn.")
            cursor.execute(
                """
                SELECT TOP (1) ma_chuyen
                FROM dbo.GiaoDichChuyenCoSo WITH (UPDLOCK, HOLDLOCK)
                WHERE ma_hoc_vien = %s AND co_so_nguon = %s
                  AND trang_thai IN ('cho_duyet', 'dang_xu_ly')
                """,
                [student_id, source_site],
            )
            if cursor.fetchone() is not None:
                raise AcademicConflict("Học viên đã có đề nghị chuyển cơ sở đang mở.")

            transfer_id = next_id(cursor, source_site, "transfer")
            cursor.execute(
                """
                INSERT INTO dbo.GiaoDichChuyenCoSo
                    (ma_chuyen, ma_hoc_vien, co_so_nguon, co_so_dich,
                     ma_tai_khoan_de_nghi, ly_do_de_nghi)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                [transfer_id, student_id, source_site, target_site, actor_id, reason],
            )
            _append_event(
                cursor, site_code=source_site, transfer_id=transfer_id,
                student_id=student_id, source_site=source_site, target_site=target_site,
                event="de_nghi", actor_id=actor_id, detail=reason,
            )
            _audit_transfer(
                cursor, site_code=source_site, actor_id=actor_id,
                action="tao_de_nghi_chuyen_co_so", transfer_id=transfer_id,
                after={"student_id": student_id, "target_site": target_site, "status": "cho_duyet"},
            )
    return {
        "transfer_id": transfer_id, "student_id": student_id,
        "student_name": str(student[3]), "source_site": source_site,
        "target_site": target_site, "status": "cho_duyet", "step": "cho_duyet",
    }


def _list_site_transfers(
    site_code: str, *, status_filter: str | None, take: int,
    visible_to_site: str | None = None,
) -> tuple[int, list[dict[str, Any]]]:
    alias = require_active_site(site_code)
    where = "(g.co_so_nguon = %s OR g.co_so_dich = %s)" if visible_to_site else "g.co_so_nguon = %s"
    params: list[Any] = [visible_to_site, visible_to_site] if visible_to_site else [site_code]
    if status_filter:
        where += " AND g.trang_thai = %s"
        params.append(status_filter)
    with connections[alias].cursor() as cursor:
        cursor.execute(
            f"SELECT COUNT_BIG(*) FROM dbo.GiaoDichChuyenCoSo AS g WHERE {where}", params
        )
        count = int(cursor.fetchone()[0])
        cursor.execute(
            f"""
            SELECT g.ma_chuyen AS transfer_id, g.ma_hoc_vien AS student_id,
                   h.slug AS student_slug, h.ho_ten AS student_name,
                   g.co_so_nguon AS source_site, g.co_so_dich AS target_site,
                   g.trang_thai AS status, g.buoc_cuoi AS step,
                   g.ma_tai_khoan_de_nghi AS requested_by,
                   g.ma_tai_khoan_quyet_dinh AS decided_by,
                   g.ly_do_de_nghi AS reason, g.ly_do_tu_choi AS rejection_reason,
                   g.ngay_tao AS created_at, g.ngay_quyet_dinh AS decided_at,
                   g.cap_nhat_luc AS updated_at,
                   CASE WHEN g.loi_cuoi IS NULL THEN NULL
                        ELSE N'Một bước chưa hoàn tất; hãy kiểm tra site và retry/đối soát.'
                   END AS last_error,
                   fee.tuition_count, fee.total_due AS tuition_total_due,
                   fee.amount_paid AS tuition_amount_paid, fee.balance AS tuition_balance,
                   CASE WHEN fee.tuition_count = 0 THEN 'chua_co_khoan_phi'
                        WHEN fee.balance <= 0 THEN 'da_dong'
                        WHEN fee.amount_paid > 0 THEN 'dong_mot_phan'
                        ELSE 'chua_dong'
                   END AS tuition_status
            FROM dbo.GiaoDichChuyenCoSo AS g
            INNER JOIN dbo.HocVien AS h
                ON h.ma_hoc_vien = g.ma_hoc_vien AND h.ma_co_so = g.co_so_nguon
            OUTER APPLY (
                SELECT COUNT_BIG(hp.ma_hoc_phi) AS tuition_count,
                       COALESCE(SUM(hp.so_tien_phai_dong - hp.giam_gia), 0) AS total_due,
                       COALESCE(SUM(hp.so_tien_da_dong), 0) AS amount_paid,
                       COALESCE(SUM(hp.so_tien_phai_dong - hp.giam_gia - hp.so_tien_da_dong), 0) AS balance
                FROM dbo.DangKy AS dk
                INNER JOIN dbo.HocPhi AS hp
                    ON hp.ma_dang_ky = dk.ma_dang_ky AND hp.ma_co_so = dk.ma_co_so
                WHERE dk.ma_co_so = g.co_so_nguon AND dk.ma_hoc_vien = g.ma_hoc_vien
            ) AS fee
            WHERE {where}
            ORDER BY g.ngay_tao DESC, g.ma_chuyen DESC
            OFFSET 0 ROWS FETCH NEXT %s ROWS ONLY
            """,
            [*params, take],
        )
        return count, _rows(cursor)


@translate_database_errors
def list_transfer_requests(
    *, role: str, user_site: str | None, requested_site: str | None,
    status_filter: str | None, limit: int, offset: int,
) -> dict[str, Any]:
    recipient_site = None
    if role == "admin_small":
        if requested_site:
            raise AcademicForbidden
        recipient_site = str(user_site or "").strip().upper()
        if not recipient_site:
            raise AcademicSiteUnavailable
        require_active_site(recipient_site)
        sites, missing = active_site_state()
    elif role in {"ke_toan", "tu_van"}:
        if requested_site:
            raise AcademicForbidden
        sites = (str(user_site or "").strip().upper(),)
        missing = ()
    elif role == "admin_big":
        if requested_site:
            site = str(requested_site).strip().upper()
            require_active_site(site)
            sites, missing = (site,), ()
        else:
            sites, missing = active_site_state()
    else:
        raise AcademicForbidden
    if not sites or not all(sites):
        raise AcademicSiteUnavailable
    take = offset + limit
    unavailable = list(missing)
    site_results, errors = read_sites_concurrently(
        sites,
        lambda site: _list_site_transfers(
            site, status_filter=status_filter, take=take,
            visible_to_site=recipient_site,
        ),
    )
    results: list[dict[str, Any]] = []
    counts = 0
    for site in sites:
        error = errors.get(site)
        if error is not None:
            if not isinstance(error, AcademicInfrastructureUnavailable):
                raise error
            unavailable.append(site)
            continue
        count, items = site_results[site]
        counts += count
        results.extend(items)
    results.sort(key=lambda item: (item["created_at"], item["source_site"], item["transfer_id"]), reverse=True)
    return {
        "complete": not unavailable,
        "missing_sites": sorted(set(unavailable)),
        "site_codes": list(sites), "count": counts,
        "limit": limit, "offset": offset,
        "results": results[offset:offset + limit],
    }


@translate_database_errors
def decide_transfer(
    *, source_site: str, transfer_id: str, actor_id: str,
    actor_role: str, actor_site: str | None,
    decision: str, reason: str | None,
) -> dict[str, Any]:
    source_site = str(source_site).strip().upper()
    if decision not in {"approve", "reject"}:
        raise AcademicInvalid("Quyết định chỉ được là duyệt hoặc từ chối.")
    if decision == "reject" and not str(reason or "").strip():
        raise AcademicInvalid("Cần nêu lý do từ chối.")
    if actor_role not in {"admin_big", "admin_small"}:
        raise AcademicForbidden
    assigned_site = str(actor_site or "").strip().upper()
    if actor_role == "admin_small" and not assigned_site:
        raise AcademicForbidden
    source_alias = require_active_site(source_site)
    with connections[source_alias].cursor() as cursor:
        cursor.execute(
            "SELECT co_so_dich FROM dbo.GiaoDichChuyenCoSo WHERE ma_chuyen = %s AND co_so_nguon = %s",
            [transfer_id, source_site],
        )
        row = cursor.fetchone()
    if row is None:
        raise AcademicNotFound
    target_site = str(row[0]).strip().upper()
    if actor_role == "admin_small" and target_site != assigned_site:
        raise AcademicForbidden
    if decision == "approve":
        _active_destination(source_site, target_site)

    with transaction.atomic(using=source_alias):
        with connections[source_alias].cursor() as cursor:
            acquire_record_lock(cursor, f"transfer:{source_site}:{transfer_id}")
            cursor.execute(
                """
                SELECT ma_hoc_vien, co_so_nguon, co_so_dich, trang_thai,
                       buoc_cuoi, ly_do_de_nghi, ly_do_tu_choi
                FROM dbo.GiaoDichChuyenCoSo WITH (UPDLOCK, HOLDLOCK)
                WHERE ma_chuyen = %s AND co_so_nguon = %s
                """,
                [transfer_id, source_site],
            )
            row = cursor.fetchone()
            if row is None:
                raise AcademicNotFound
            student_id, source, target = str(row[0]), str(row[1]), str(row[2])
            if actor_role == "admin_small" and target.strip().upper() != assigned_site:
                raise AcademicForbidden
            current_status, current_step = str(row[3]), str(row[4])
            if current_status in {"dang_xu_ly", "hoan_tat"} and decision == "approve":
                pass
            elif current_status == "tu_choi" and decision == "reject" and str(row[6] or "") == str(reason or ""):
                return {
                    "transfer_id": transfer_id, "status": "tu_choi",
                    "step": "tu_choi", "complete": True,
                }
            elif current_status != "cho_duyet":
                raise AcademicConflict("Đề nghị đã được quyết định hoặc không còn ở trạng thái chờ duyệt.")
            elif decision == "approve":
                cursor.execute(
                    "SELECT trang_thai FROM dbo.HocVien WITH (UPDLOCK, HOLDLOCK) "
                    "WHERE ma_hoc_vien = %s AND ma_co_so = %s",
                    [student_id, source_site],
                )
                student = cursor.fetchone()
                if student is None:
                    raise AcademicNotFound
                if str(student[0]).lower() != "dang_hoc":
                    raise AcademicConflict("Học viên không còn ở trạng thái đang học tại cơ sở nguồn.")
                cursor.execute(
                    """
                    SELECT TOP (1) 1
                    FROM dbo.DangKy AS d WITH (UPDLOCK, HOLDLOCK)
                    INNER JOIN dbo.HocPhi AS hp
                        ON hp.ma_dang_ky = d.ma_dang_ky AND hp.ma_co_so = d.ma_co_so
                    WHERE d.ma_co_so = %s AND d.ma_hoc_vien = %s
                      AND d.trang_thai IN ('da_dang_ky', 'dang_hoc')
                      AND hp.so_tien_phai_dong - hp.giam_gia - hp.so_tien_da_dong > 0
                    """,
                    [source_site, student_id],
                )
                if cursor.fetchone() is not None:
                    raise AcademicConflict("Học viên còn công nợ học phí; không thể duyệt chuyển cơ sở.")
                cursor.execute(
                    """
                    UPDATE dbo.GiaoDichChuyenCoSo
                    SET trang_thai = 'dang_xu_ly', buoc_cuoi = 'da_tiep_nhan',
                        ma_tai_khoan_quyet_dinh = %s, ngay_quyet_dinh = SYSUTCDATETIME(),
                        cap_nhat_luc = SYSUTCDATETIME(), ly_do_tu_choi = NULL
                    WHERE ma_chuyen = %s AND trang_thai = 'cho_duyet'
                    """,
                    [actor_id, transfer_id],
                )
                if cursor.rowcount != 1:
                    raise AcademicConflict("Đề nghị vừa được xử lý bởi một yêu cầu khác.")
                _append_event(
                    cursor, site_code=source_site, transfer_id=transfer_id,
                    student_id=student_id, source_site=source, target_site=target,
                    event="duyet", actor_id=actor_id,
                )
                _audit_transfer(
                    cursor, site_code=source_site, actor_id=actor_id,
                    action="duyet_chuyen_co_so", transfer_id=transfer_id,
                    before={"status": "cho_duyet"}, after={"status": "dang_xu_ly", "step": "da_tiep_nhan"},
                )
            elif decision == "reject":
                if not reason:
                    raise AcademicInvalid("Cần nêu lý do từ chối.")
                cursor.execute(
                    """
                    UPDATE dbo.GiaoDichChuyenCoSo
                    SET trang_thai = 'tu_choi', buoc_cuoi = 'tu_choi',
                        ma_tai_khoan_quyet_dinh = %s, ly_do_tu_choi = %s,
                        ngay_quyet_dinh = SYSUTCDATETIME(), cap_nhat_luc = SYSUTCDATETIME()
                    WHERE ma_chuyen = %s AND trang_thai = 'cho_duyet'
                    """,
                    [actor_id, reason, transfer_id],
                )
                if cursor.rowcount != 1:
                    raise AcademicConflict("Đề nghị vừa được xử lý bởi một yêu cầu khác.")
                _append_event(
                    cursor, site_code=source_site, transfer_id=transfer_id,
                    student_id=student_id, source_site=source, target_site=target,
                    event="tu_choi", actor_id=actor_id, detail=reason,
                )
                _audit_transfer(
                    cursor, site_code=source_site, actor_id=actor_id,
                    action="tu_choi_chuyen_co_so", transfer_id=transfer_id,
                    before={"status": "cho_duyet"}, after={"status": "tu_choi", "reason": reason},
                )
                return {"transfer_id": transfer_id, "status": "tu_choi", "step": "tu_choi", "complete": True}
    return {
        "transfer_id": transfer_id, "status": "dang_xu_ly",
        "step": "da_tiep_nhan", "complete": False,
        "source_site": source_site, "target_site": target,
    }


def _transfer_snapshot(source_site: str, transfer_id: str) -> dict[str, Any]:
    alias = require_active_site(source_site)
    with connections[alias].cursor() as cursor:
        cursor.execute(
            """
            SELECT g.ma_chuyen, g.ma_hoc_vien, g.co_so_nguon, g.co_so_dich,
                   g.trang_thai, g.buoc_cuoi, g.ma_tai_khoan_quyet_dinh,
                   h.slug, h.co_so_goc, h.ma_tai_khoan, h.ho_ten, h.ngay_sinh,
                   h.gioi_tinh, h.sdt, h.email, h.dia_chi, h.ngay_nhap_hoc, h.trang_thai,
                   h.avatar_public_id, h.avatar_secure_url
            FROM dbo.GiaoDichChuyenCoSo AS g
            INNER JOIN dbo.HocVien AS h
                ON h.ma_hoc_vien = g.ma_hoc_vien AND h.ma_co_so = g.co_so_nguon
            WHERE g.ma_chuyen = %s AND g.co_so_nguon = %s
            """,
            [transfer_id, source_site],
        )
        row = cursor.fetchone()
    if row is None:
        raise AcademicNotFound
    keys = (
        "transfer_id", "student_id", "source_site", "target_site", "status", "step",
        "decided_by", "slug", "origin_site", "account_id", "full_name", "birth_date",
        "gender", "phone", "email", "address", "enrolled_on", "student_status",
        "avatar_public_id", "avatar_secure_url",
    )
    snapshot = dict(zip(keys, row))
    if bool(snapshot["avatar_public_id"]) != bool(snapshot["avatar_secure_url"]):
        raise AcademicConflict("Metadata ảnh học viên chưa đầy đủ; cần đối soát trước khi chuyển.")
    return snapshot


def _create_destination_profile(snapshot: dict[str, Any], actor_id: str) -> None:
    target_site = str(snapshot["target_site"])
    target_alias = require_active_site(target_site)
    with transaction.atomic(using=target_alias):
        with connections[target_alias].cursor() as cursor:
            acquire_record_lock(cursor, f"transfer-destination:{target_site}:{snapshot['transfer_id']}")
            cursor.execute(
                """
                SELECT ma_su_kien FROM dbo.LichSuChuyenCoSo WITH (UPDLOCK, HOLDLOCK)
                WHERE ma_chuyen = %s AND site_ghi = %s AND su_kien = 'tao_ho_so_dich'
                """,
                [snapshot["transfer_id"], target_site],
            )
            event_exists = cursor.fetchone() is not None
            cursor.execute(
                """
                SELECT slug, co_so_goc, ma_tai_khoan, ho_ten, ngay_sinh, gioi_tinh,
                       sdt, email, dia_chi, ngay_nhap_hoc, avatar_public_id,
                       avatar_secure_url, trang_thai
                FROM dbo.HocVien WITH (UPDLOCK, HOLDLOCK)
                WHERE ma_hoc_vien = %s AND ma_co_so = %s
                """,
                [snapshot["student_id"], target_site],
            )
            current = cursor.fetchone()
            created = current is None
            returning = False
            expected = (
                snapshot["origin_site"], snapshot["account_id"], snapshot["full_name"],
                snapshot["birth_date"], snapshot["gender"],
                snapshot["phone"], snapshot["email"], snapshot["address"],
                snapshot["enrolled_on"], snapshot["avatar_public_id"],
                snapshot["avatar_secure_url"],
            )
            if current is None:
                if event_exists:
                    raise AcademicConflict("Sự kiện đã tồn tại nhưng thiếu hồ sơ đích; cần đối soát.")
                target_slug = available_student_slug(cursor, snapshot["full_name"], snapshot["slug"])
                cursor.execute(
                    """
                    INSERT INTO dbo.HocVien
                        (ma_hoc_vien, slug, ma_co_so, co_so_goc, ma_tai_khoan, ho_ten,
                         ngay_sinh, gioi_tinh, sdt, email, dia_chi, ngay_nhap_hoc,
                         avatar_public_id, avatar_secure_url, trang_thai)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'bao_luu')
                    """,
                    [snapshot["student_id"], target_slug, target_site,
                     snapshot["origin_site"], snapshot["account_id"], snapshot["full_name"],
                     snapshot["birth_date"], snapshot["gender"], snapshot["phone"],
                     snapshot["email"], snapshot["address"], snapshot["enrolled_on"],
                     snapshot["avatar_public_id"], snapshot["avatar_secure_url"]],
                )
            elif not event_exists and str(current[-1]).lower() == "da_chuyen_di":
                if current[1] != snapshot["origin_site"] or (
                    current[2] is not None and current[2] != snapshot["account_id"]
                ):
                    raise AcademicConflict("Hồ sơ cũ không khớp danh tính học viên chuyển về.")
                cursor.execute(
                    """
                    SELECT TOP (1) 1 FROM dbo.LichSuChuyenCoSo AS e
                    WHERE e.ma_hoc_vien = %s AND e.site_ghi = %s AND e.co_so_nguon = %s
                      AND e.su_kien = 'cap_nhat_ho_so_nguon'
                      AND NOT EXISTS (
                          SELECT 1 FROM dbo.GiaoDichChuyenCoSo AS g
                          WHERE g.ma_hoc_vien = %s AND g.co_so_nguon = %s
                            AND g.trang_thai IN ('cho_duyet', 'dang_xu_ly')
                      )
                    """,
                    [snapshot["student_id"], target_site, target_site, snapshot["student_id"], target_site],
                )
                if cursor.fetchone() is None:
                    raise AcademicConflict("Chưa xác nhận hồ sơ cũ đã rời cơ sở và hoàn tất giao dịch trước.")
                cursor.execute(
                    """
                    UPDATE dbo.HocVien
                    SET ma_tai_khoan = %s, ho_ten = %s, ngay_sinh = %s, gioi_tinh = %s,
                        sdt = %s, email = %s, dia_chi = %s, ngay_nhap_hoc = %s,
                        avatar_public_id = %s, avatar_secure_url = %s, trang_thai = 'bao_luu'
                    WHERE ma_hoc_vien = %s AND ma_co_so = %s AND trang_thai = 'da_chuyen_di'
                    """,
                    [*expected[1:], snapshot["student_id"], target_site],
                )
                if cursor.rowcount != 1:
                    raise AcademicConflict("Hồ sơ cũ vừa thay đổi; hãy retry giao dịch chuyển về.")
                returning = True
            else:
                actual = tuple(current[1:-1])
                if not event_exists or actual != expected or str(current[-1]).lower() not in {"bao_luu", "dang_hoc"}:
                    raise AcademicConflict("Đã tồn tại hồ sơ khác tại cơ sở đích; cần đối soát trước khi chuyển.")
            _append_event(
                cursor, site_code=target_site, transfer_id=str(snapshot["transfer_id"]),
                student_id=str(snapshot["student_id"]), source_site=str(snapshot["source_site"]),
                target_site=target_site, event="tao_ho_so_dich", actor_id=actor_id,
            )
            if created or returning:
                _audit_transfer(
                    cursor, site_code=target_site, actor_id=actor_id,
                    action="tiep_nhan_lai_hoc_vien" if returning else "tao_ho_so_hoc_vien_chuyen_den",
                    transfer_id=str(snapshot["transfer_id"]),
                    before={"student_status": "da_chuyen_di"} if returning else None,
                    after={"student_id": snapshot["student_id"], "status": "bao_luu"},
                )


def _checkpoint_source(snapshot: dict[str, Any], actor_id: str, step: str, status: str | None = None) -> None:
    source_site = str(snapshot["source_site"])
    alias = get_site_database_alias(source_site)
    with transaction.atomic(using=alias):
        with connections[alias].cursor() as cursor:
            cursor.execute(
                "SELECT ma_hoc_vien, co_so_dich, trang_thai, buoc_cuoi "
                "FROM dbo.GiaoDichChuyenCoSo WITH (UPDLOCK, HOLDLOCK) "
                "WHERE ma_chuyen = %s AND co_so_nguon = %s",
                [snapshot["transfer_id"], source_site],
            )
            row = cursor.fetchone()
            if row is None:
                raise AcademicNotFound
            current_step = str(row[3])
            step_order = {"da_tiep_nhan": 1, "da_tao_ho_so_dich": 2, "da_cap_nhat_nguon": 3, "hoan_tat": 4}
            if step_order.get(current_step, 0) > step_order.get(step, 0):
                return
            if current_step == step:
                return
            cursor.execute(
                """
                UPDATE dbo.GiaoDichChuyenCoSo
                SET buoc_cuoi = %s, trang_thai = COALESCE(%s, trang_thai),
                    cap_nhat_luc = SYSUTCDATETIME(), loi_cuoi = NULL
                WHERE ma_chuyen = %s AND co_so_nguon = %s
                """,
                [step, status, snapshot["transfer_id"], source_site],
            )
            if step == "da_tao_ho_so_dich":
                _append_event(
                    cursor, site_code=source_site, transfer_id=str(snapshot["transfer_id"]),
                    student_id=str(row[0]), source_site=source_site, target_site=str(row[1]),
                    event="xac_nhan_ho_so_dich", actor_id=actor_id,
                )
            elif step == "hoan_tat":
                _append_event(
                    cursor, site_code=source_site, transfer_id=str(snapshot["transfer_id"]),
                    student_id=str(row[0]), source_site=source_site, target_site=str(row[1]),
                    event="hoan_tat", actor_id=actor_id,
                )
            _audit_transfer(
                cursor, site_code=source_site, actor_id=actor_id,
                action="cap_nhat_tien_trinh_chuyen_co_so", transfer_id=str(snapshot["transfer_id"]),
                before={"step": current_step}, after={"step": step, "status": status or str(row[2])},
            )


def _mark_source_student_transferred(snapshot: dict[str, Any], actor_id: str) -> None:
    source_site = str(snapshot["source_site"])
    alias = get_site_database_alias(source_site)
    with transaction.atomic(using=alias):
        with connections[alias].cursor() as cursor:
            acquire_record_lock(cursor, f"student-transfer:{source_site}:{snapshot['student_id']}")
            cursor.execute(
                "SELECT trang_thai, buoc_cuoi FROM dbo.GiaoDichChuyenCoSo WITH (UPDLOCK, HOLDLOCK) "
                "WHERE ma_chuyen = %s AND co_so_nguon = %s",
                [snapshot["transfer_id"], source_site],
            )
            transfer = cursor.fetchone()
            if transfer is None:
                raise AcademicNotFound
            cursor.execute(
                "SELECT trang_thai FROM dbo.HocVien WITH (UPDLOCK, HOLDLOCK) "
                "WHERE ma_hoc_vien = %s AND ma_co_so = %s",
                [snapshot["student_id"], source_site],
            )
            student = cursor.fetchone()
            if student is None:
                raise AcademicNotFound
            if str(student[0]).lower() == "da_chuyen_di":
                if str(transfer[0]).lower() in {"dang_xu_ly", "hoan_tat"} and str(transfer[1]).lower() in {
                    "da_cap_nhat_nguon", "hoan_tat",
                }:
                    return
                raise AcademicConflict("Hồ sơ nguồn đã chuyển nhưng tiến trình chưa ghi nhận mốc tương ứng; cần đối soát.")
            if str(student[0]).lower() != "dang_hoc":
                raise AcademicConflict("Hồ sơ nguồn không còn ở trạng thái đang học.")
            if str(transfer[0]).lower() != "dang_xu_ly" or str(transfer[1]).lower() not in {
                "da_tao_ho_so_dich", "da_cap_nhat_nguon",
            }:
                raise AcademicConflict("Giao dịch chưa ở đúng mốc để cập nhật hồ sơ nguồn.")

            cursor.execute(
                """
                SELECT d.ma_lop, COUNT_BIG(*)
                FROM dbo.DangKy AS d WITH (UPDLOCK, HOLDLOCK)
                WHERE d.ma_co_so = %s AND d.ma_hoc_vien = %s
                  AND d.trang_thai IN ('da_dang_ky', 'dang_hoc')
                GROUP BY d.ma_lop
                ORDER BY d.ma_lop
                """,
                [source_site, snapshot["student_id"]],
            )
            class_counts = cursor.fetchall()
            for class_id, count in class_counts:
                cursor.execute(
                    "SELECT si_so_hien_tai FROM dbo.LopHoc WITH (UPDLOCK, HOLDLOCK) "
                    "WHERE ma_co_so = %s AND ma_lop = %s",
                    [source_site, str(class_id)],
                )
                class_row = cursor.fetchone()
                if class_row is None:
                    raise AcademicConflict("Không tìm thấy lớp nguồn để đối soát sĩ số.")
                stored_count = int(class_row[0])
                cursor.execute(
                    "SELECT COUNT_BIG(*) FROM dbo.DangKy WITH (UPDLOCK, HOLDLOCK) "
                    "WHERE ma_co_so = %s AND ma_lop = %s AND trang_thai IN ('da_dang_ky', 'dang_hoc')",
                    [source_site, str(class_id)],
                )
                actual_count = int(cursor.fetchone()[0])
                if stored_count != actual_count:
                    raise AcademicConflict("Sĩ số lưu trong lớp không khớp số đăng ký còn hiệu lực; cần đối soát.")
                cursor.execute(
                    """
                    UPDATE dbo.LopHoc WITH (UPDLOCK, HOLDLOCK)
                    SET si_so_hien_tai = si_so_hien_tai - %s
                    WHERE ma_co_so = %s AND ma_lop = %s AND si_so_hien_tai = %s
                      AND si_so_hien_tai >= %s
                    """,
                    [int(count), source_site, str(class_id), stored_count, int(count)],
                )
                if cursor.rowcount != 1:
                    raise AcademicConflict("Sĩ số lớp nguồn không khớp; cần đối soát trước khi chuyển.")
            cursor.execute(
                """
                UPDATE dbo.DangKy SET trang_thai = 'chuyen_di'
                WHERE ma_co_so = %s AND ma_hoc_vien = %s
                  AND trang_thai IN ('da_dang_ky', 'dang_hoc')
                """,
                [source_site, snapshot["student_id"]],
            )
            cursor.execute(
                "UPDATE dbo.HocVien SET trang_thai = 'da_chuyen_di' "
                "WHERE ma_co_so = %s AND ma_hoc_vien = %s AND trang_thai = 'dang_hoc'",
                [source_site, snapshot["student_id"]],
            )
            if cursor.rowcount != 1:
                raise AcademicConflict("Hồ sơ nguồn vừa thay đổi; giao dịch đã được rollback.")
            _append_event(
                cursor, site_code=source_site, transfer_id=str(snapshot["transfer_id"]),
                student_id=str(snapshot["student_id"]), source_site=source_site,
                target_site=str(snapshot["target_site"]), event="cap_nhat_ho_so_nguon",
                actor_id=actor_id,
            )
            _audit_transfer(
                cursor, site_code=source_site, actor_id=actor_id,
                action="danh_dau_hoc_vien_da_chuyen_di", transfer_id=str(snapshot["transfer_id"]),
                before={"student_status": "dang_hoc"},
                after={"student_status": "da_chuyen_di", "enrollments": "chuyen_di"},
            )
            cursor.execute(
                """
                UPDATE dbo.GiaoDichChuyenCoSo
                SET buoc_cuoi = 'da_cap_nhat_nguon', cap_nhat_luc = SYSUTCDATETIME(), loi_cuoi = NULL
                WHERE ma_chuyen = %s AND co_so_nguon = %s AND trang_thai = 'dang_xu_ly'
                """,
                [snapshot["transfer_id"], source_site],
            )


def _activate_destination(snapshot: dict[str, Any], actor_id: str) -> None:
    target_site = str(snapshot["target_site"])
    alias = require_active_site(target_site)
    with transaction.atomic(using=alias):
        with connections[alias].cursor() as cursor:
            cursor.execute(
                "SELECT trang_thai FROM dbo.HocVien WITH (UPDLOCK, HOLDLOCK) "
                "WHERE ma_hoc_vien = %s AND ma_co_so = %s",
                [snapshot["student_id"], target_site],
            )
            student = cursor.fetchone()
            if student is None:
                raise AcademicConflict("Chưa có hồ sơ đích để kích hoạt.")
            status = str(student[0]).lower()
            if status == "bao_luu":
                cursor.execute(
                    "UPDATE dbo.HocVien SET trang_thai = 'dang_hoc' "
                    "WHERE ma_hoc_vien = %s AND ma_co_so = %s AND trang_thai = 'bao_luu'",
                    [snapshot["student_id"], target_site],
                )
                if cursor.rowcount != 1:
                    raise AcademicConflict("Hồ sơ đích vừa thay đổi; hãy retry giao dịch.")
                activated = True
            elif status != "dang_hoc":
                raise AcademicConflict("Hồ sơ đích có trạng thái không thể kích hoạt.")
            else:
                activated = False
            _append_event(
                cursor, site_code=target_site, transfer_id=str(snapshot["transfer_id"]),
                student_id=str(snapshot["student_id"]), source_site=str(snapshot["source_site"]),
                target_site=target_site, event="hoan_tat", actor_id=actor_id,
            )
            if activated:
                _audit_transfer(
                    cursor, site_code=target_site, actor_id=actor_id,
                    action="kich_hoat_hoc_vien_tai_co_so_dich", transfer_id=str(snapshot["transfer_id"]),
                    before={"student_status": "bao_luu"},
                    after={"student_id": snapshot["student_id"], "student_status": "dang_hoc"},
                )
            publish_notification(
                cursor,
                site_code=target_site,
                event_key=f"transfer-received:{snapshot['transfer_id']}",
                category="transfer",
                severity="success",
                audience="site_staff",
                title="Học viên mới đã chuyển đến",
                message=(
                    f"{snapshot['full_name']} ({snapshot['slug']}) đã chuyển đến từ {snapshot['source_site']}. "
                    "Tư vấn & xếp lớp vui lòng chọn lớp và phòng phù hợp."
                ),
                target_path="/admin/classes",
            )


def _record_retryable_transfer_error(source_site: str, transfer_id: str, actor_id: str) -> None:
    alias = require_active_site(source_site)
    safe_message = "Một site hoặc bước điều phối chưa sẵn sàng; giao dịch được giữ để retry/đối soát."
    with transaction.atomic(using=alias):
        with connections[alias].cursor() as cursor:
            cursor.execute(
                """
                SELECT ma_hoc_vien, co_so_dich, trang_thai, loi_cuoi
                FROM dbo.GiaoDichChuyenCoSo WITH (UPDLOCK, HOLDLOCK)
                WHERE ma_chuyen = %s AND co_so_nguon = %s
                """,
                [transfer_id, source_site],
            )
            row = cursor.fetchone()
            if row is None or str(row[2]).lower() != "dang_xu_ly" or row[3] == safe_message:
                return
            cursor.execute(
                "UPDATE dbo.GiaoDichChuyenCoSo SET loi_cuoi = %s, cap_nhat_luc = SYSUTCDATETIME() "
                "WHERE ma_chuyen = %s AND co_so_nguon = %s AND trang_thai = 'dang_xu_ly'",
                [safe_message, transfer_id, source_site],
            )
            _append_event(
                cursor, site_code=source_site, transfer_id=transfer_id,
                student_id=str(row[0]), source_site=source_site, target_site=str(row[1]),
                event="that_bai", actor_id=actor_id, detail=safe_message,
            )
            _audit_transfer(
                cursor, site_code=source_site, actor_id=actor_id,
                action="loi_tam_thoi_chuyen_co_so", transfer_id=transfer_id,
                after={"status": "dang_xu_ly", "retryable": True},
            )


# Errors THROWn by dbo.sp_chuyen_co_so_2pc / sp_chuyen_co_so_nhan_2pc (migration 50) that mean the data is not in a state
# the transfer may proceed from; everything else (link, DTC, lock, configuration) is infrastructure and can be retried.
_TWO_PHASE_CONFLICT_CODES = {
    "51513", "51515", "51516", "51517", "51518", "51519", "51523", "51526", "51527", "51528", "51529", "51530", "51531", "51532",
}


def _two_phase_link(source_site: str, target_site: str) -> str | None:
    links = getattr(settings, "TRANSFER_2PC_LINKED_SERVERS", {}) or {}
    linked = (links.get(source_site) or {}).get(target_site)
    return str(linked) if linked else None


def _two_phase_pull_link(source_site: str, target_site: str) -> str | None:
    """Linked server on the TARGET that reaches the source, when the target coordinates the transfer (pull mode)."""
    links = getattr(settings, "TRANSFER_2PC_PULL_LINKED_SERVERS", {}) or {}
    linked = (links.get(target_site) or {}).get(source_site)
    return str(linked) if linked else None


def _raise_two_phase_error(exc: DatabaseError) -> None:
    text = " ".join(str(arg) for arg in exc.args)
    found = re.search(r"\((51\d{3})\)", text)
    if found and found.group(1) in _TWO_PHASE_CONFLICT_CODES:
        message = re.search(r"\[SQL Server\](.*?)\s*\(51\d{3}\)", text, re.S)
        raise AcademicConflict((message.group(1).strip() if message else "Giao dịch phân tán bị từ chối; dữ liệu giữ nguyên.")) from exc
    raise AcademicInfrastructureUnavailable from exc


def _execute_two_phase_pull(snapshot: dict[str, Any], actor_id: str, linked_server: str) -> None:
    """Same all-or-nothing transfer, but the TARGET site opens the distributed transaction and reaches the source through its own
    linked server (no linked server from the source to the target is needed)."""
    source_site = str(snapshot["source_site"])
    target_site = str(snapshot["target_site"])
    target_alias = get_site_database_alias(target_site)
    source_db = str(connections[get_site_database_alias(source_site)].settings_dict["NAME"])
    base_slug = make_slug(str(snapshot["full_name"]), snapshot["slug"], max_length=160)
    try:
        with connections[target_alias].cursor() as cursor:
            cursor.execute(
                "SET NOCOUNT ON; EXEC dbo.sp_chuyen_co_so_2pc_tu_dich @ma_chuyen = %s, @linked_server = %s, "
                "@db_nguon = %s, @slug_goc = %s, @actor = %s",
                [snapshot["transfer_id"], linked_server, source_db, base_slug, actor_id],
            )
            cursor.fetchall()
    except DatabaseError as exc:
        _raise_two_phase_error(exc)


def _execute_two_phase(snapshot: dict[str, Any], actor_id: str, linked_server: str) -> None:
    """Move the whole transfer in ONE distributed transaction (MS DTC): the destination profile and the source updates
    commit together or not at all, so no state exists where the student is half moved."""
    source_site = str(snapshot["source_site"])
    target_site = str(snapshot["target_site"])
    source_alias = get_site_database_alias(source_site)
    target_db = str(connections[get_site_database_alias(target_site)].settings_dict["NAME"])
    base_slug = make_slug(str(snapshot["full_name"]), snapshot["slug"], max_length=160)
    try:
        with connections[source_alias].cursor() as cursor:
            cursor.execute(
                "SET NOCOUNT ON; EXEC dbo.sp_chuyen_co_so_2pc @ma_chuyen = %s, @linked_server = %s, "
                "@db_dich = %s, @slug_goc = %s, @actor = %s",
                [snapshot["transfer_id"], linked_server, target_db, base_slug, actor_id],
            )
            cursor.fetchall()
    except DatabaseError as exc:
        _raise_two_phase_error(exc)


@translate_database_errors
def execute_approved_transfer(*, source_site: str, transfer_id: str, actor_id: str) -> dict[str, Any]:
    source_site = str(source_site).strip().upper()
    snapshot = _transfer_snapshot(source_site, transfer_id)
    state = str(snapshot["status"]).lower()
    step = str(snapshot["step"]).lower()
    if state == "hoan_tat":
        return {"transfer_id": transfer_id, "status": state, "step": step, "complete": True}
    if state != "dang_xu_ly":
        raise AcademicConflict("Chỉ giao dịch đã được duyệt mới được thực hiện.")
    _active_destination(str(snapshot["source_site"]), str(snapshot["target_site"]))
    try:
        linked_server = _two_phase_link(str(snapshot["source_site"]), str(snapshot["target_site"]))
        pull_link = None if linked_server else _two_phase_pull_link(str(snapshot["source_site"]), str(snapshot["target_site"]))
        if step == "da_tiep_nhan" and (linked_server or pull_link):
            if linked_server:
                _execute_two_phase(snapshot, actor_id, linked_server)
            else:
                _execute_two_phase_pull(snapshot, actor_id, pull_link)
            return {
                "transfer_id": transfer_id, "status": "hoan_tat", "step": "hoan_tat", "complete": True,
                "source_site": str(snapshot["source_site"]), "target_site": str(snapshot["target_site"]),
                "mechanism": "2PC",
            }
        if step == "da_tiep_nhan":
            _create_destination_profile(snapshot, actor_id)
            _checkpoint_source(snapshot, actor_id, "da_tao_ho_so_dich")
            step = "da_tao_ho_so_dich"
        if step == "da_tao_ho_so_dich":
            _mark_source_student_transferred(snapshot, actor_id)
            step = "da_cap_nhat_nguon"
        if step == "da_cap_nhat_nguon":
            _activate_destination(snapshot, actor_id)
            _checkpoint_source(snapshot, actor_id, "hoan_tat", "hoan_tat")
            step = "hoan_tat"
    except AcademicInfrastructureUnavailable:
        try:
            _record_retryable_transfer_error(source_site, transfer_id, actor_id)
        except AcademicInfrastructureUnavailable:
            pass
        raise
    return {
        "transfer_id": transfer_id, "status": "hoan_tat" if step == "hoan_tat" else "dang_xu_ly",
        "step": step, "complete": step == "hoan_tat",
        "source_site": str(snapshot["source_site"]), "target_site": str(snapshot["target_site"]),
    }


@translate_database_errors
def retry_transfer(*, source_site: str, transfer_id: str, actor_id: str) -> dict[str, Any]:
    source_site = str(source_site).strip().upper()
    alias = require_active_site(source_site)
    with transaction.atomic(using=alias):
        with connections[alias].cursor() as cursor:
            cursor.execute(
                "SELECT trang_thai, buoc_cuoi FROM dbo.GiaoDichChuyenCoSo WITH (UPDLOCK, HOLDLOCK) "
                "WHERE ma_chuyen = %s AND co_so_nguon = %s",
                [transfer_id, source_site],
            )
            row = cursor.fetchone()
            if row is None:
                raise AcademicNotFound
            if str(row[0]).lower() == "hoan_tat":
                return {"transfer_id": transfer_id, "status": "hoan_tat", "step": str(row[1]), "complete": True}
            # that_bai is terminal: reopening it could collide with a newer open request.
            if str(row[0]).lower() != "dang_xu_ly":
                raise AcademicConflict("Chỉ giao dịch đã duyệt và chưa hoàn tất mới được retry.")
            _audit_transfer(
                cursor, site_code=source_site, actor_id=actor_id,
                action="retry_chuyen_co_so", transfer_id=transfer_id,
                before={"status": str(row[0]), "step": str(row[1])},
                after={"status": "dang_xu_ly", "step": str(row[1])},
            )
    return execute_approved_transfer(source_site=source_site, transfer_id=transfer_id, actor_id=actor_id)
