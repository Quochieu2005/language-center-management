from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase
from rest_framework.test import APIClient
from core.auth.service_common import AuthenticatedUser

from core.classes import public_enrollment
from core.classes.serializers import PublicEnrollmentCreateSerializer
from core.classes.services import ClassConflict
from core.classes.public_views import PublicEnrollmentEmailThrottle
from core.students import identity
from core.students.identity import StudentEmailConflict


class PublicEnrollmentTests(SimpleTestCase):
    def test_email_throttle_uses_normalized_email_and_client_ip(self):
        throttle = PublicEnrollmentEmailThrottle()

        def key(email):
            request = SimpleNamespace(data={"email": email}, META={"REMOTE_ADDR": "192.0.2.1"})
            return throttle.get_cache_key(request, None)

        self.assertEqual(key("Student@example.com"), key(" student@EXAMPLE.com "))
        self.assertNotEqual(key("student@example.com"), key("other@example.com"))

    def test_serializer_normalizes_email_and_rejects_invalid_phone(self):
        serializer = PublicEnrollmentCreateSerializer(data={
            "site_code": "q1",
            "class_id": "Q1-LH-000001",
            "full_name": " Nguyễn Văn A ",
            "email": " Student@Example.com ",
            "phone": "0912 345 678",
        })
        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(serializer.validated_data["site_code"], "Q1")
        self.assertEqual(serializer.validated_data["email"], "student@example.com")

        invalid = PublicEnrollmentCreateSerializer(data={
            "site_code": "Q1", "class_id": "Q1-LH-000001",
            "full_name": "Nguyễn Văn A", "email": "student@example.com",
            "phone": "not-a-phone",
        })
        self.assertFalse(invalid.is_valid())
        self.assertIn("phone", invalid.errors)

    def test_registration_creates_local_student_then_calls_existing_enrollment_flow(self):
        cursor = MagicMock()
        cursor.__enter__.return_value = cursor
        cursor.__exit__.return_value = False
        cursor.fetchall.return_value = []
        connection = MagicMock()
        connection.cursor.return_value = cursor
        enrollment_result = {"created": True}

        with (
            patch.object(identity, "reserve_email", return_value="digest"),
            patch.object(identity, "get_site_connection", return_value=connection),
            patch.object(public_enrollment, "get_site_database_alias", return_value="q1"),
            patch.object(public_enrollment, "connections", {"q1": connection}),
            patch.object(public_enrollment.transaction, "atomic", return_value=nullcontext()),
            patch.object(public_enrollment, "_active_site"),
            patch.object(public_enrollment, "_acquire_named_lock"),
            patch.object(public_enrollment, "_next_identifier", return_value="Q1-HV-000001"),
            patch.object(public_enrollment, "make_slug", return_value="nguyen-van-a"),
            patch.object(public_enrollment, "_audit"),
            patch.object(public_enrollment, "register_student_to_class", return_value=enrollment_result) as register,
        ):
            result = public_enrollment.create_public_enrollment(
                site_code="q1", class_id="Q1-LH-000001", full_name="Nguyễn Văn A",
                email="student@example.com", phone=None, remote_ip="127.0.0.1",
            )

        self.assertTrue(any("INSERT INTO dbo.HocVien" in call.args[0] for call in cursor.execute.call_args_list))
        register.assert_called_once_with(
            site_code="Q1", student_id="Q1-HV-000001", class_id="Q1-LH-000001",
            actor_id=None, remote_ip="127.0.0.1",
        )
        self.assertEqual(result["site_code"], "Q1")
        self.assertTrue(result["accepted"])

    def test_registration_rejects_email_found_at_another_site(self):
        with (
            patch.object(identity, "reserve_email", side_effect=StudentEmailConflict("reserved elsewhere")),
        ):
            with self.assertRaises(ClassConflict):
                public_enrollment.create_public_enrollment(
                    site_code="Q1", class_id="Q1-LH-000001", full_name="Nguyễn Văn A",
                    email="student@example.com", phone=None, remote_ip="127.0.0.1",
                )

    def test_authenticated_enrollment_uses_session_profile_instead_of_submitted_identity(self):
        client = APIClient()
        client.force_authenticate(AuthenticatedUser("ACCOUNT", "own@example.com", "own", "own", "hoc_vien", "Q1", "OWN-STUDENT"))
        with patch("core.classes.public_views.register_student_to_class", return_value={"created": True}) as register:
            response = client.post("/api/v1/public/enrollments/", {
                "site_code": "Q1", "class_id": "Q1-LH-000001", "full_name": "Other person",
                "email": "other@example.com",
            }, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(register.call_args.kwargs["student_id"], "OWN-STUDENT")
        self.assertEqual(register.call_args.kwargs["actor_id"], "ACCOUNT")

    def test_authenticated_enrollment_cannot_write_another_site(self):
        client = APIClient()
        client.force_authenticate(AuthenticatedUser("ACCOUNT", "own@example.com", "own", "own", "hoc_vien", "Q1", "OWN-STUDENT"))
        with patch("core.classes.public_views.register_student_to_class") as register:
            response = client.post("/api/v1/public/enrollments/", {
                "site_code": "TD", "class_id": "TD-LH-000001", "full_name": "Student",
                "email": "own@example.com",
            }, format="json")
        self.assertEqual(response.status_code, 409)
        register.assert_not_called()

    def test_anonymous_enrollment_reaches_public_flow_without_crashing(self):
        # UNAUTHENTICATED_USER is None, so request.user is None for visitors: this used to raise a 500.
        client = APIClient()
        with patch("core.classes.public_views.create_public_enrollment",
                   return_value={"site_code": "Q1", "class_id": "Q1-LH-000001", "accepted": True,
                                 "already_registered": False}) as create:
            response = client.post("/api/v1/public/enrollments/", {
                "site_code": "Q1", "class_id": "Q1-LH-000001", "full_name": "Khach",
                "email": "khach@example.com",
            }, format="json")
        self.assertEqual(response.status_code, 201)
        create.assert_called_once()
        self.assertIn("cấp tài khoản sau", response.json()["message"])
