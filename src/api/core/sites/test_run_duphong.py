import json

from django.test import SimpleTestCase

from run_duphong import STANDBY_DB, standby_environment


class StandbyEnvironmentTests(SimpleTestCase):
    def test_q1_uses_td_server_with_standby_database(self):
        sites = {
            "Q1": {"name": "q1", "host": "a", "trusted_connection": True},
            "TD": {"name": "td", "host": "b", "user": "u", "password": "p"},
        }
        result = standby_environment({"SITE_DATABASES_JSON": json.dumps(sites)})
        changed = json.loads(result["SITE_DATABASES_JSON"])

        self.assertEqual(changed["Q1"], {"name": STANDBY_DB, "host": "b", "user": "u", "password": "p"})
        self.assertEqual(changed["TD"], sites["TD"])
        self.assertEqual(result["TRANSFER_2PC_LINKED_SERVERS_JSON"], "{}")
        self.assertNotIn(result["MONHOC_PUBLISHER_SITE_CODE"], changed)
