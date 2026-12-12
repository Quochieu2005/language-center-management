"""Chạy THẬT hai kiểm tra từ máy Q1 và ghi kết quả (văn bản) vào JSON để kết xuất thành ảnh.

E-3.3-01: Query A (phiên bản + danh sách bảng) trên QLTTNN_Q1.
E-3.1-02: Test-NetConnection cổng 1433 tới từng site khác (địa chỉ được che, không ghi IP).
Chạy bằng python của API (.venv): python docs/evidence/scripts/q1_command_evidence.py
Kết quả: docs/evidence/ANH-BAO-CAO/q1-command-output.json. Ảnh do render_q1_evidence.py tạo.
"""
import datetime
import json
import re
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
API = os.path.join(ROOT, "src", "api")
OUT = os.path.join(ROOT, "docs", "evidence", "ANH-BAO-CAO")
os.makedirs(OUT, exist_ok=True)
os.chdir(API)
sys.path.insert(0, API)
os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings"
import django

django.setup()
from django.conf import settings
from django.db import connections

from core.sites.connections import get_site_database_alias


def table(cursor):
    cols = [c[0] for c in cursor.description]
    rows = [[("" if v is None else str(v)) for v in r] for r in cursor.fetchall()]
    widths = [max(len(c), *(len(r[i]) for r in rows)) if rows else len(c) for i, c in enumerate(cols)]
    line = "  ".join(c.ljust(widths[i]) for i, c in enumerate(cols))
    sep = "  ".join("-" * widths[i] for i in range(len(cols)))
    return "\n".join([line, sep] + ["  ".join(v.ljust(widths[i]) for i, v in enumerate(r)) for r in rows]) + f"\n\n({len(rows)} row(s) affected)"


result = {"chay_luc": datetime.datetime.now().astimezone().isoformat(timespec="seconds")}
with connections[get_site_database_alias("Q1")].cursor() as cur:
    cur.execute("SELECT @@SERVERNAME AS may, DB_NAME() AS db, CAST(SERVERPROPERTY('ProductVersion') AS varchar(30)) AS phien_ban, "
                "CAST(SERVERPROPERTY('Edition') AS varchar(60)) AS edition")
    version = table(cur)
    cur.execute("SELECT name FROM sys.tables WHERE is_ms_shipped = 0 ORDER BY name")
    tables = table(cur)
result["query_a"] = {"lenh": "SELECT @@SERVERNAME AS may, DB_NAME() AS db,\n       SERVERPROPERTY('ProductVersion') AS phien_ban, SERVERPROPERTY('Edition') AS edition;\n"
                     "SELECT name FROM sys.tables WHERE is_ms_shipped = 0 ORDER BY name;", "ket_qua": version + "\n\n" + tables}

net = []
for site in ("Q7", "TD"):
    host = str(connections[get_site_database_alias(site)].settings_dict["HOST"])
    port = str(connections[get_site_database_alias(site)].settings_dict["PORT"] or 1433)
    ps = (f"$r = Test-NetConnection -ComputerName '{host}' -Port {port} -WarningAction SilentlyContinue; "
          "'ComputerName     : <dia chi ZeroTier cua " + site + ">'; 'RemotePort      : ' + $r.RemotePort; "
          "'InterfaceAlias  : ' + $r.InterfaceAlias; 'TcpTestSucceeded : ' + $r.TcpTestSucceeded")
    out = subprocess.run([shutil.which("pwsh") or shutil.which("powershell") or "C:/Windows/System32/WindowsPowerShell/v1.0/powershell.exe", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=60).stdout.strip()
    net.append((site, f"Test-NetConnection -ComputerName <dia chi ZeroTier cua {site}> -Port {port}", re.sub(r"\[[0-9a-f]{16}\]", "[da che]", out.replace(host, "<dia chi>"))))
result["ket_noi"] = net
json.dump(result, open(os.path.join(OUT, "q1-command-output.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("ok", [n[0] for n in net])
