from django.http import QueryDict
from django.test import SimpleTestCase

from core.students.serializers import StudentListQuerySerializer


class StudentListQueryTests(SimpleTestCase):
    def _parse(self, query: str):
        serializer = StudentListQuerySerializer(data=QueryDict(query))
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data

    def test_missing_account_issued_means_no_filter(self):
        # DRF reads a missing boolean in a QueryDict as False, which hid every student with an account.
        self.assertIsNone(self._parse("site_code=Q1")["account_issued"])

    def test_explicit_account_issued_filter_is_kept(self):
        self.assertIs(self._parse("account_issued=true")["account_issued"], True)
        self.assertIs(self._parse("account_issued=false")["account_issued"], False)
