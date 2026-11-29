"""Read-only comparison of one site's schema with a reference site (default Q1): which objects the other site is missing.

Compares tables, columns, check constraints, foreign keys, indexes, triggers, sequences and procedures by name. SQL Server
replication system objects (``MS*``, ``sys*``, ``tr_MS*``, ``sp_MS*``) are ignored. Objects that exist only on the authority
(account replication queue, NguoiDung profile, email reservation tables, the account trigger) are listed separately because a
non-authority site is not expected to have them. Note: the limited application login can only see objects it has permissions on,
so a "missing" object may be a visibility limit; run it with MIGRATION_ADMIN_USER/MIGRATION_ADMIN_PASSWORD for the full picture.

    src/api/.venv/Scripts/python.exe db/tools/schema_diff.py --site Q7           # Q1 is the reference
    src/api/.venv/Scripts/python.exe db/tools/schema_diff.py --site TD --reference Q1
"""

import argparse
import json
import os
import re
import sys

import pyodbc
from dotenv import load_dotenv

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
load_dotenv(os.path.join(ROOT, "src", "api", ".env"))

AUTHORITY_ONLY_TABLES = {"DatChoEmailHocVien", "DongBoTaiKhoan", "NguoiDung", "TrangThaiKhoEmail"}
AUTHORITY_ONLY_PREFIX = ("NguoiDung", "DatChoEmail", "DongBoTaiKhoan", "TrangThaiKhoEmail")
REPLICATION_NOISE = re.compile(r"^(MS|sys|tr_MS|sp_MS|uc1|uci_|ucMS|ci?_|c1sys|nc3sys|nci_MS|idx_sys|PK__MS|PK__sys|PK__TrangTha|syspub|systran)", re.I)

QUERIES = {
    "bang": "SELECT name FROM sys.tables",
    "cot": "SELECT t.name + '.' + c.name FROM sys.columns c JOIN sys.tables t ON t.object_id = c.object_id",
    "check": "SELECT name FROM sys.check_constraints",
    "khoa_ngoai": "SELECT name FROM sys.foreign_keys",
    "chi_muc": "SELECT i.name FROM sys.indexes i JOIN sys.tables t ON t.object_id = i.object_id WHERE i.name IS NOT NULL",
    "trigger": "SELECT name FROM sys.triggers",
    "sequence": "SELECT name FROM sys.sequences",
    "thu_tuc": "SELECT name FROM sys.procedures",
}


def connect(site):
    cfg = json.loads(os.environ["SITE_DATABASES_JSON"])[site]
    encrypt = "yes" if os.getenv("SQL_SERVER_ENCRYPT", "true").lower() in ("1", "true", "yes") else "no"
    trust = "yes" if os.getenv("SQL_SERVER_TRUST_SERVER_CERTIFICATE", "false").lower() in ("1", "true", "yes") else "no"
    admin_user, admin_password = os.getenv("MIGRATION_ADMIN_USER"), os.getenv("MIGRATION_ADMIN_PASSWORD")
    if admin_user and admin_password:
        auth = f"UID={admin_user};PWD={admin_password};"
    elif cfg.get("trusted_connection") is True:
        auth = "Trusted_Connection=yes;"
    else:
        auth = f"UID={cfg['user']};PWD={cfg['password']};"
    cs = (f"DRIVER={{ODBC Driver 18 for SQL Server}};SERVER={cfg['host']},{cfg.get('port', 1433)};DATABASE={cfg['name']};"
          f"{auth}Encrypt={encrypt};TrustServerCertificate={trust};Connection Timeout=10")
    return pyodbc.connect(cs, autocommit=True).cursor()


def objects(cursor):
    out = {}
    for kind, sql in QUERIES.items():
        cursor.execute(sql)
        out[kind] = {str(row[0]) for row in cursor.fetchall()}
    return out


def authority_only(kind, name):
    base = name.split(".")[0]
    return base in AUTHORITY_ONLY_TABLES or base.startswith(AUTHORITY_ONLY_PREFIX) or "NguoiDung" in name or "queue_replication" in name \
        or name.startswith(("CK_NguoiDung", "FK_NguoiDung", "PK_NguoiDung", "UQ_NguoiDung"))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--site", required=True)
    parser.add_argument("--reference", default="Q1")
    args = parser.parse_args()
    ref, other = objects(connect(args.reference.upper())), objects(connect(args.site.upper()))
    total_missing = 0
    for kind in QUERIES:
        missing = sorted(n for n in ref[kind] - other[kind] if not REPLICATION_NOISE.match(n.split(".")[-1]) and not REPLICATION_NOISE.match(n))
        expected_absent = [n for n in missing if authority_only(kind, n)]
        real = [n for n in missing if n not in expected_absent]
        total_missing += len(real)
        print(f"[{kind}] thiếu ở {args.site}: {len(real)}" + (f" (+{len(expected_absent)} chỉ có ở authority, không tính)" if expected_absent else ""))
        for name in real:
            print("   -", name)
    print(f"Tổng đối tượng thiếu (không tính của authority và hệ thống replication): {total_missing}")


if __name__ == "__main__":
    main()
