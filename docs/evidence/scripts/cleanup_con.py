"""Remove only the rows created by real_con.py at a site (classes LABA/LABR/LABM, students LABA/LABB/LABX)."""
import os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
os.chdir(os.path.join(ROOT, "src", "api")); sys.path.insert(0, os.getcwd())
os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings"
import django; django.setup()
from django.db import connections, transaction
from core.sites.connections import get_site_database_alias
from core.management.commands.seed_lab_data import REMOVE_STEPS
SITE = sys.argv[1].upper() if len(sys.argv) > 1 else "Q1"
APPLY = "--apply" in sys.argv
alias = get_site_database_alias(SITE)
pats = [f"{SITE}-LH-LABA%", f"{SITE}-LH-LABR%", f"{SITE}-LH-LABM%"]
spats = [f"{SITE}-HV-LABA%", f"{SITE}-HV-LABB%", f"{SITE}-HV-LABX%"]
with transaction.atomic(using=alias), connections[alias].cursor() as cur:
    for table, pred in REMOVE_STEPS:
        for p in pats:
            cur.execute(f"{'DELETE' if APPLY else 'SELECT COUNT(*)'} FROM dbo.{table} WHERE {pred}", [p])
            print(table, p, cur.rowcount if APPLY else cur.fetchone()[0])
    for p in spats:
        cur.execute(f"{'DELETE' if APPLY else 'SELECT COUNT(*)'} FROM dbo.HocVien WHERE ma_hoc_vien LIKE %s", [p])
        print("HocVien", p, cur.rowcount if APPLY else cur.fetchone()[0])
