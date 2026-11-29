from contextlib import nullcontext
import hashlib
from types import SimpleNamespace
from unittest.mock import patch

from django.db import DatabaseError
from django.test import SimpleTestCase, override_settings
from rest_framework.test import APIRequestFactory, force_authenticate

from core.catalog import course_services, public_courses, services
from core.catalog.serializers import (
    SharedCourseCreateSerializer,
    SharedCoursePatchSerializer,
    SharedSubjectPatchSerializer,
)
from core.catalog.views import SharedCourseCollectionView, SharedCourseDetailView, SharedSubjectDetailView


class SharedCatalogPermissionTests(SimpleTestCase):
    def test_only_admin_big_can_write_shared_subjects(self):
        request = APIRequestFactory().patch(
            "/api/v1/admin/shared/subjects/english/",
            {"ten_mon": "English A1"},
            format="json",
            HTTP_IDEMPOTENCY_KEY="request-0001",
        )
        force_authenticate(
            request,
            user=SimpleNamespace(
                is_authenticated=True, pk="Q1-TK-1", role="admin_small", account_id="Q1-TK-1"
            ),
        )
        with patch("core.catalog.views.update_shared_subject") as update:
            response = SharedSubjectDetailView.as_view()(request, slug="english")

        self.assertEqual(response.status_code, 403)
        update.assert_not_called()

class PublicCourseCatalogTests(SimpleTestCase):
    sites = (
        ("Q1", "Cơ sở Quận 1", "hoat_dong"),
        ("Q7", "Cơ sở Quận 7", "hoat_dong"),
        ("TD", "Cơ sở Thủ Đức", "hoat_dong"),
    )
    course = {
        "course_id": "KH-EN-01",
        "slug": "english-a1",
        "subject_id": "MH-ENG",
        "subject_slug": "tieng-anh",
        "subject_name": "Tiếng Anh",
        "name": "Tiếng Anh A1",
        "level": "A1",
        "session_count": 24,
        "thoi_luong_so": 3,
        "thoi_luong_don_vi": "thang",
        "standard_fee": 4200000,
        "version": 1,
    }

    @override_settings(AUTH_SESSION_SITE_CODE="Q1")
    @patch.object(public_courses, "_read_site_snapshot")
    @patch.object(public_courses, "_read_site_catalog", return_value=sites)
    def test_global_list_uses_site_rows_and_only_open_class_sites(self, _catalog, read_snapshot):
        read_snapshot.side_effect = lambda site, _today: (
            self.sites,
            {"KH-EN-01": self.course.copy()},
            {"KH-EN-01": 0 if site == "Q7" else 1},
        )

        result = public_courses.list_public_courses()

        self.assertTrue(result["complete"])
        self.assertEqual(result["scope"], "GLOBAL")
        self.assertEqual(result["results"][0]["name"], "Tiếng Anh A1")
        self.assertEqual(
            [branch["site_code"] for branch in result["results"][0]["branches"]],
            ["Q1", "TD"],
        )

    @override_settings(AUTH_SESSION_SITE_CODE="Q1")
    @patch.object(public_courses, "_read_site_catalog", return_value=sites)
    @patch.object(public_courses, "_read_site_snapshot")
    def test_unavailable_site_is_reported_without_claiming_complete_data(self, read_snapshot, _catalog):
        def snapshot(site, _today):
            if site == "Q7":
                raise DatabaseError("injected unavailable site")
            return self.sites, {"KH-EN-01": self.course.copy()}, {"KH-EN-01": 1}

        read_snapshot.side_effect = snapshot

        result = public_courses.list_public_courses()

        self.assertFalse(result["complete"])
        self.assertEqual(result["missing_sites"], ["Q7"])
        self.assertEqual(
            [branch["site_code"] for branch in result["results"][0]["branches"]],
            ["Q1", "TD"],
        )


class _FakeCourseQueue:
    """In-memory stand-in for course_sync_queue (intents/ACK status normally kept in Logs)."""

    def __init__(self):
        self.operations = {}

    def _view(self, operation):
        return {**operation, "pending_sites": tuple(operation["pending"]),
                "status": operation["status"], "detail": operation.get("detail")}

    def get_operation(self, _alias, operation_id, *, available_sites=None):
        operation = self.operations.get(operation_id)
        return self._view(operation) if operation else None

    def get_pending_operations(self, _alias, *, limit=20, available_sites=None):
        return [self._view(op) for op in self.operations.values() if op["status"] != "hoan_tat"][:limit]

    def get_review_operations(self, _alias):
        return [self._view(op) for op in self.operations.values() if op["status"] == "can_doi_soat"]

    def insert_operation(self, _alias, operation):
        pending = tuple(operation.get("pending_sites", operation["target_sites"]))
        self.operations[operation["operation_id"]] = {
            **operation, "target_sites": tuple(operation["target_sites"]),
            "initial_pending_sites": pending, "pending": pending, "status": "cho_dong_bo",
        }
        return operation

    def mark_manual_retry(self, _alias, _operation_id):
        return None

    def save_progress(self, _alias, operation_id, *, pending_sites, detail=None, needs_review=False):
        operation = self.operations.get(operation_id)
        if operation is None:
            return
        operation["pending"] = tuple(sorted(set(pending_sites)))
        operation["detail"] = detail
        operation["status"] = "can_doi_soat" if needs_review else ("hoan_tat" if not pending_sites else "cho_dong_bo")


class SharedCourseReplicationTests(SimpleTestCase):
    def setUp(self):
        self.queue = _FakeCourseQueue()
        queue_patchers = [
            patch.object(course_services, name, getattr(self.queue, name))
            for name in ("get_operation", "get_pending_operations", "get_review_operations",
                         "insert_operation", "mark_manual_retry", "save_progress")
        ]
        fake_cursor = SimpleNamespace(execute=lambda *_args, **_kwargs: None, fetchall=lambda: [])
        self.patchers = [
            patch.object(course_services, "active_site_state", return_value=(("Q1", "Q7", "TD"), ())),
            patch.object(course_services, "get_site_database_alias", side_effect=lambda site: f"site_{site.lower()}"),
            patch.object(course_services, "get_site_connection", return_value=SimpleNamespace(cursor=lambda: nullcontext(fake_cursor))),
            patch.object(course_services, "connections", {"site_q1": SimpleNamespace(cursor=lambda: nullcontext())}),
            patch.object(course_services, "acquire_record_lock"),
            patch.object(course_services.transaction, "atomic", side_effect=lambda using: nullcontext()),
            patch.object(course_services, "_check_subject_replicas"),
            *queue_patchers,
        ]
        for patcher in self.patchers:
            patcher.start()
            self.addCleanup(patcher.stop)

    def _seed_operation(self, *, key, action, request_hash, before, after, pending):
        """A retry always follows an intent the first attempt saved in coordinator Logs."""
        self.queue.insert_operation("site_q1", {
            "operation_id": hashlib.sha256(key.encode("utf-8")).hexdigest(), "actor_id": "Q1-TK-1",
            "action": action, "slug": (after or before)["slug"], "course_id": (after or before)["ma_khoa_hoc"],
            "request_hash": request_hash, "before": before, "after": after,
            "target_sites": ("Q1", "Q7", "TD"), "pending_sites": pending,
        })

    def _course(self, version=1, name="Tiếng Anh A1"):
        return {
            "ma_khoa_hoc": "KH-EN-A1", "slug": "tieng-anh-a1", "ma_mon": "MH-ENG",
            "ten_khoa_hoc": name, "trinh_do": "A1", "so_buoi": 24,
            "thoi_luong_so": 3, "thoi_luong_don_vi": "thang",
            "hoc_phi_chuan": 4200000, "phien_ban": version,
        }

    @override_settings(AUTH_SESSION_SITE_CODE="Q1")
    @patch.object(course_services, "_apply_site")
    @patch.object(course_services, "_read_site_course", return_value=(None, None))
    def test_create_replicates_course_and_ack_to_every_active_site(self, _read, apply):
        course = {key: value for key, value in self._course().items() if key != "phien_ban"}

        result = course_services.create_shared_course(
            course=course, idempotency_key="course-create-001", actor_id="Q1-TK-1"
        )

        self.assertTrue(result["complete"])
        self.assertEqual(result["phien_ban"], 1)
        self.assertEqual(result["sites"], ["Q1", "Q7", "TD"])
        self.assertEqual(apply.call_count, 3)
        self.assertTrue(all(call.kwargs["before"] is None for call in apply.call_args_list))

    @override_settings(AUTH_SESSION_SITE_CODE="Q1")
    @patch.object(course_services, "_apply_site")
    @patch.object(course_services, "_read_site_course")
    def test_create_retry_writes_only_site_without_ack(self, read, apply):
        course = {key: value for key, value in self._course().items() if key != "phien_ban"}
        request_hash = hashlib.sha256(course_services._json({
            "action": "tao", "slug": course["slug"], "payload": course,
        }).encode("utf-8")).hexdigest()
        after = self._course()
        ack = {"record_id": after["ma_khoa_hoc"], "action": "tao", "before": None,
               "after": after, "request_hash": request_hash}
        read.side_effect = lambda site, **_kwargs: (after.copy(), ack) if site in {"Q1", "TD"} else (None, None)
        self._seed_operation(key="course-create-001", action="tao", request_hash=request_hash,
                             before=None, after=after, pending=("Q7",))

        result = course_services.create_shared_course(
            course=course, idempotency_key="course-create-001", actor_id="Q1-TK-1"
        )

        self.assertTrue(result["complete"])
        self.assertTrue(result["idempotent_replay"])
        apply.assert_called_once()
        self.assertEqual(apply.call_args.kwargs["site"], "Q7")

    @override_settings(AUTH_SESSION_SITE_CODE="Q1")
    @patch.object(course_services, "_apply_site")
    @patch.object(course_services, "_read_site_course")
    def test_ack_site_that_moved_on_through_later_edits_is_not_a_conflict(self, read, apply):
        """Two edits queued while Q7 was down: replaying the first must not fail just because Q1/TD already hold the later version."""
        course = {key: value for key, value in self._course().items() if key != "phien_ban"}
        request_hash = hashlib.sha256(course_services._json({
            "action": "tao", "slug": course["slug"], "payload": course,
        }).encode("utf-8")).hexdigest()
        after = self._course()
        later = {**after, "phien_ban": after["phien_ban"] + 2, "hoc_phi_chuan": after["hoc_phi_chuan"] + 1}
        ack = {"record_id": after["ma_khoa_hoc"], "action": "tao", "before": None,
               "after": after, "request_hash": request_hash}
        read.side_effect = lambda site, **_kwargs: (later.copy(), ack) if site in {"Q1", "TD"} else (None, None)
        self._seed_operation(key="course-create-003", action="tao", request_hash=request_hash,
                             before=None, after=after, pending=("Q7",))

        result = course_services.create_shared_course(
            course=course, idempotency_key="course-create-003", actor_id="Q1-TK-1"
        )

        self.assertTrue(result["complete"])
        apply.assert_called_once()
        self.assertEqual(apply.call_args.kwargs["site"], "Q7")

    @override_settings(AUTH_SESSION_SITE_CODE="Q1")
    @patch.object(course_services, "_apply_site")
    @patch.object(course_services, "_read_site_course")
    def test_update_increments_version_and_replicates_to_all_sites(self, read, apply):
        before = self._course()
        read.return_value = (before, None)

        result = course_services.update_shared_course(
            slug=before["slug"], patch={"ten_khoa_hoc": "Tiếng Anh A1 mới"},
            idempotency_key="course-update-001", actor_id="Q1-TK-1",
        )

        self.assertTrue(result["complete"])
        self.assertEqual(result["ten_khoa_hoc"], "Tiếng Anh A1 mới")
        self.assertEqual(result["phien_ban"], 2)
        self.assertEqual(apply.call_count, 3)
        self.assertTrue(all(call.kwargs["before"] == before for call in apply.call_args_list))

    @override_settings(AUTH_SESSION_SITE_CODE="Q1")
    @patch.object(course_services, "_read_site_course", return_value=(None, None))
    @patch.object(course_services, "_apply_site")
    def test_remote_write_failure_returns_retryable_partial_result(self, apply, _read):
        course = {key: value for key, value in self._course().items() if key != "phien_ban"}

        def fail_q7(**kwargs):
            if kwargs["site"] == "Q7":
                raise DatabaseError("injected site failure")

        apply.side_effect = fail_q7
        result = course_services.create_shared_course(
            course=course, idempotency_key="course-create-002", actor_id="Q1-TK-1"
        )

        self.assertFalse(result["complete"])
        self.assertEqual(result["missing_sites"], ["Q7"])
        self.assertEqual(result["sites"], ["Q1", "TD"])

    @override_settings(AUTH_SESSION_SITE_CODE="Q1")
    @patch.object(course_services, "_delete_course_replicas")
    @patch.object(course_services, "_read_site_course")
    def test_delete_replicates_only_after_matching_catalog_is_found(self, read, delete):
        before = self._course()
        read.return_value = (before, None)

        result = course_services.delete_shared_course(
            slug=before["slug"], idempotency_key="course-delete-001", actor_id="Q1-TK-1"
        )

        self.assertTrue(result["deleted"])
        self.assertTrue(result["complete"])
        self.assertEqual(result["sites"], ["Q1", "Q7", "TD"])
        delete.assert_called_once()
        self.assertEqual(delete.call_args.kwargs["before"], before)

    @override_settings(AUTH_SESSION_SITE_CODE="Q1")
    @patch.object(course_services, "_delete_course_replicas")
    @patch.object(course_services, "_read_site_course")
    def test_delete_retry_resumes_sites_without_ack(self, read, delete):
        before = self._course()
        request_hash = hashlib.sha256(course_services._json({
            "action": "xoa", "slug": before["slug"], "payload": {},
        }).encode("utf-8")).hexdigest()
        ack = {"record_id": before["ma_khoa_hoc"], "action": "xoa", "before": before,
               "after": None, "request_hash": request_hash}
        read.side_effect = lambda site, **_kwargs: (None, ack) if site in {"Q1", "Q7"} else (before, None)
        self._seed_operation(key="course-delete-001", action="xoa", request_hash=request_hash,
                             before=before, after=None, pending=("TD",))

        result = course_services.delete_shared_course(
            slug=before["slug"], idempotency_key="course-delete-001", actor_id="Q1-TK-1"
        )

        self.assertTrue(result["idempotent_replay"])
        self.assertEqual(delete.call_args.kwargs["events"], {"Q1": ack, "Q7": ack, "TD": None})

    def test_delete_replicates_unused_course_and_blocks_referenced_course(self):
        before = self._course()

        class Cursor:
            def __init__(self, site_state):
                self.site_state, self.rows = site_state, []

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def execute(self, sql, _params=None):
                if "FROM dbo.KhoaHoc WITH" in sql:
                    self.rows = [tuple(before[field] for field in (
                        "ma_khoa_hoc", "slug", "ma_mon", "ten_khoa_hoc", "trinh_do",
                        "so_buoi", "thoi_luong_so", "thoi_luong_don_vi",
                        "hoc_phi_chuan", "phien_ban",
                    ))] if self.site_state["present"] else []
                elif "FROM dbo.LopHoc" in sql:
                    self.rows = [("Q7-LH-1",)] if self.site_state["referenced"] else []
                elif sql.startswith("DELETE FROM dbo.KhoaHoc"):
                    self.site_state["delete_count"] += 1
                    self.site_state["present"] = False
                    self.rows = []
                else:
                    self.rows = []

            def fetchall(self):
                return self.rows

        def create_states(referenced_site=None):
            states = {
                site: {"present": True, "delete_count": 0, "referenced": site == referenced_site}
                for site in ("Q1", "Q7", "TD")
            }
            connections_by_alias = {
                f"site_{site.lower()}": SimpleNamespace(
                    cursor=lambda site_state=site_state: Cursor(site_state)
                )
                for site, site_state in states.items()
            }
            return states, connections_by_alias

        sites = ("Q1", "Q7", "TD")
        event_ids = {site: f"KHDEL-{site}-key" for site in sites}
        states, connections_by_alias = create_states()
        with patch.object(course_services, "connections", connections_by_alias):
            course_services._delete_course_replicas(
                sites=sites, registry_alias="site_q1", before=before,
                events={site: None for site in sites}, event_ids=event_ids,
                request_hash="hash", actor_id="Q1-TK-1",
            )
        self.assertEqual(sum(site_state["delete_count"] for site_state in states.values()), 3)

        states, connections_by_alias = create_states(referenced_site="Q7")
        with patch.object(course_services, "connections", connections_by_alias):
            with self.assertRaises(course_services.SharedCatalogConflict):
                course_services._delete_course_replicas(
                    sites=sites, registry_alias="site_q1", before=before,
                    events={site: None for site in sites}, event_ids=event_ids,
                    request_hash="hash", actor_id="Q1-TK-1",
                )

        self.assertEqual(sum(site_state["delete_count"] for site_state in states.values()), 0)

    def test_admin_small_cannot_delete_shared_courses(self):
        request = APIRequestFactory().delete(
            "/api/v1/admin/courses/tieng-anh-a1/", HTTP_IDEMPOTENCY_KEY="course-delete-001"
        )
        force_authenticate(request, user=SimpleNamespace(
            is_authenticated=True, pk="Q1-TK-1", role="admin_small", account_id="Q1-TK-1"
        ))
        with patch("core.catalog.views.delete_shared_course") as delete:
            response = SharedCourseDetailView.as_view()(request, slug="tieng-anh-a1")

        self.assertEqual(response.status_code, 403)
        delete.assert_not_called()

    def test_create_serializer_derives_slug_and_rejects_unknown_fields(self):
        payload = {
            "ma_khoa_hoc": "KH-EN-A1", "ma_mon": "MH-ENG", "ten_khoa_hoc": "Tiếng Anh A1",
            "trinh_do": "A1", "so_buoi": 24, "thoi_luong_so": 3,
            "thoi_luong_don_vi": "thang", "hoc_phi_chuan": 4200000,
        }
        serializer = SharedCourseCreateSerializer(data=payload)

        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(serializer.validated_data["slug"], "tieng-anh-a1")

        serializer = SharedCourseCreateSerializer(data={**payload, "is_active": True})

        self.assertFalse(serializer.is_valid())
        self.assertIn("is_active", serializer.errors)

    def test_course_code_accepts_custom_prefixes_on_create_and_update(self):
        payload = {
            "ma_khoa_hoc": "KH-EN-A1", "ma_mon": "MH-ENG", "ten_khoa_hoc": "Tiếng Anh A1",
            "trinh_do": "A1", "so_buoi": 24, "thoi_luong_so": 3,
            "thoi_luong_don_vi": "thang", "hoc_phi_chuan": 4200000,
        }
        for course_code in ("FG", "KH-EN-A1", "KHCT-TOEIC-450-550", "KHZ-TOEIC-450-550CX", "HK-TOEIC-450-550", "ABC1-TOEIC-450-550"):
            with self.subTest(course_code=course_code):
                create_serializer = SharedCourseCreateSerializer(data={**payload, "ma_khoa_hoc": course_code})
                self.assertTrue(create_serializer.is_valid(), create_serializer.errors)
                update_serializer = SharedCoursePatchSerializer(data={"ma_khoa_hoc": course_code})
                self.assertTrue(update_serializer.is_valid(), update_serializer.errors)

        for invalid_code in ("1HK-TOEIC-450", "HK--TOEIC-450", "HK-TOEIC-", "-FG", "FG-"):
            with self.subTest(invalid_code=invalid_code):
                create_serializer = SharedCourseCreateSerializer(data={**payload, "ma_khoa_hoc": invalid_code})
                self.assertFalse(create_serializer.is_valid())
                update_serializer = SharedCoursePatchSerializer(data={"ma_khoa_hoc": invalid_code})
                self.assertFalse(update_serializer.is_valid())

    def test_admin_small_cannot_create_shared_courses(self):
        request = APIRequestFactory().post(
            "/api/v1/admin/courses/", {"ma_khoa_hoc": "KH-EN-A1"},
            format="json", HTTP_IDEMPOTENCY_KEY="course-create-001",
        )
        force_authenticate(request, user=SimpleNamespace(
            is_authenticated=True, pk="Q1-TK-1", role="admin_small", account_id="Q1-TK-1"
        ))
        with patch("core.catalog.views.create_shared_course") as create:
            response = SharedCourseCollectionView.as_view()(request)

        self.assertEqual(response.status_code, 403)
        create.assert_not_called()
