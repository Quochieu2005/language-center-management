"""Chạy THẬT ba kiểm tra về Q7 từ máy Q1 và ghi kết quả (văn bản) vào JSON để kết xuất thành ảnh.

1. Cấu hình Linked Server LS_Q7 trên Q1 (sys.servers) và `SELECT TOP 5 ... FROM LS_Q7.QLTTNN_Q7.dbo.CoSo`.
2. `BEGIN DISTRIBUTED TRANSACTION ... COMMIT` qua LS_Q7.
3. Kết quả `db/tools/schema_diff.py --site Q7`.
Địa chỉ máy được che (không ghi IP). Kết quả: docs/evidence/Q7-MSDTC/2026-11-30/command-output.json. Ảnh do render_command_evidence.py tạo.
"""
import datetime
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
API = os.path.join(ROOT, "src", "api")
OUT = os.path.join(ROOT, "docs", "evidence", "Q7-MSDTC", "2026-11-30")
os.makedirs(OUT, exist_ok=True)
os.chdir(API)
sys.path.insert(0, API)
os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings"
import django

django.setup()
import pyodbc
from django.db import connections

from core.sites.connections import get_site_database_alias

q1 = connections[get_site_database_alias("Q1")].settings_dict
cs = ("DRIVER={ODBC Driver 18 for SQL Server};SERVER=%s,%s;DATABASE=%s;Trusted_Connection=yes;Encrypt=yes;TrustServerCertificate=yes"
      % (q1["HOST"], q1["PORT"], q1["NAME"]))
cur = pyodbc.connect(cs, autocommit=True).cursor()


def table(cursor):
    cols = [c[0] for c in cursor.description]
    rows = [[("" if v is None else str(v)) for v in r] for r in cursor.fetchall()]
    widths = [max(len(c), *(len(r[i]) for r in rows)) if rows else len(c) for i, c in enumerate(cols)]
    line = "  ".join(c.ljust(widths[i]) for i, c in enumerate(cols))
    sep = "  ".join("-" * widths[i] for i in range(len(cols)))
    return "\n".join([line, sep] + ["  ".join(v.ljust(widths[i]) for i, v in enumerate(r)) for r in rows]) + f"\n\n({len(rows)} row(s) affected)"


result = {"chay_luc": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "may": "DESKTOP-CK4K90F (Q1)"}

cur.execute("SELECT name AS linked_server, product, provider, "
            "CASE WHEN data_source LIKE '%,1433' THEN '<dia chi ZeroTier cua Q7>,1433' ELSE '<an>' END AS data_source, "
            "is_rpc_out_enabled AS rpc_out, is_data_access_enabled AS data_access, "
            "is_remote_proc_transaction_promotion_enabled AS promotion_dtc FROM sys.servers WHERE name = 'LS_Q7'")
result["cau_hinh"] = {"lenh": "SELECT name, product, provider, data_source, is_rpc_out_enabled, is_data_access_enabled,\n       is_remote_proc_transaction_promotion_enabled\nFROM sys.servers WHERE name = 'LS_Q7';", "ket_qua": table(cur)}

cur.execute("SET NOCOUNT ON; SELECT TOP 5 ma_co_so, ten_co_so, trang_thai FROM LS_Q7.QLTTNN_Q7.dbo.CoSo ORDER BY ma_co_so")
result["doc_qua_ls"] = {"lenh": "SELECT TOP 5 ma_co_so, ten_co_so, trang_thai\nFROM LS_Q7.QLTTNN_Q7.dbo.CoSo ORDER BY ma_co_so;", "ket_qua": table(cur)}

try:
    cur.execute("SET NOCOUNT ON; SET XACT_ABORT ON; BEGIN DISTRIBUTED TRANSACTION; SELECT TOP 1 ma_co_so INTO #t FROM LS_Q7.QLTTNN_Q7.dbo.CoSo; COMMIT TRANSACTION;")
    dtc = "Commands completed successfully."
except Exception as exc:  # noqa
    dtc = "LOI: " + str(exc)[:300]
result["dtc"] = {"lenh": "SET XACT_ABORT ON;\nBEGIN DISTRIBUTED TRANSACTION;\nSELECT TOP 1 ma_co_so INTO #t FROM LS_Q7.QLTTNN_Q7.dbo.CoSo;\nCOMMIT TRANSACTION;", "ket_qua": dtc}

venv_python = os.path.join(API, ".venv", "Scripts", "python.exe")
out = subprocess.run([venv_python, os.path.join(ROOT, "db", "tools", "schema_diff.py"), "--site", "Q7"], capture_output=True, text=True,
                     encoding="utf-8", errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8"}, cwd=ROOT)
lines = [ln for ln in out.stdout.splitlines() if ln.strip()]
# giữ dòng tổng hợp theo loại và dòng tổng cuối để ảnh gọn, đúng thứ tự gốc
result["schema_diff"] = {"lenh": "python db/tools/schema_diff.py --site Q7", "ket_qua": "\n".join(lines)}

json.dump(result, open(os.path.join(OUT, "command-output.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("dtc:", dtc)
print("tong:", lines[-1] if lines else "(khong co)")
