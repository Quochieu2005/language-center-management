"""Chạy THẬT sp_replmonitorhelpsubscription trên database distribution của Q1 và ghi kết quả (văn bản) vào JSON để kết xuất thành ảnh E-3.6-01-02.

Chạy bằng python của API (.venv): python docs/evidence/scripts/q1_replication_evidence.py
Kết quả: docs/evidence/ANH-BAO-CAO/q1-replication-output.json. Ảnh do `render_q1_evidence.py repl` tạo (python hệ thống có Playwright).
Tên máy Subscriber được giữ nguyên (không phải bí mật); không ghi địa chỉ IP hay mật khẩu.
"""
import datetime
import json
import os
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
import pyodbc
from django.db import connections

from core.sites.connections import get_site_database_alias

STATUS = {1: "1 = Started", 2: "2 = Succeeded", 3: "3 = In progress", 4: "4 = Idle", 5: "5 = Retrying", 6: "6 = Failed"}
q1 = connections[get_site_database_alias("Q1")].settings_dict
cs = ("DRIVER={ODBC Driver 18 for SQL Server};SERVER=%s,%s;DATABASE=distribution;Trusted_Connection=yes;Encrypt=yes;TrustServerCertificate=yes"
      % (q1["HOST"], q1["PORT"]))
cur = pyodbc.connect(cs, autocommit=True).cursor()
cur.execute("EXEC sp_replmonitorhelpsubscription @publisher = @@SERVERNAME, @publication_type = 0")
cols = [c[0] for c in cur.description]
rows = []
for record in cur.fetchall():
    d = dict(zip(cols, record))
    rows.append([str(d["publication"]), str(d["subscriber"]), str(d["subscriber_db"]), STATUS.get(int(d["status"]), str(d["status"])),
                 str(d["warning"]), str(d["latency"]), str(d["last_distsync"])[:19]])
head = ["publication", "subscriber", "subscriber_db", "status", "warning", "latency", "last_distsync"]
widths = [max(len(head[i]), *(len(r[i]) for r in rows)) for i in range(len(head))]
text = "\n".join(["  ".join(h.ljust(widths[i]) for i, h in enumerate(head)), "  ".join("-" * w for w in widths)]
                 + ["  ".join(v.ljust(widths[i]) for i, v in enumerate(r)) for r in rows]) + f"\n\n({len(rows)} row(s) affected)"
result = {"chay_luc": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
          "lenh": "USE distribution;\nEXEC sp_replmonitorhelpsubscription @publisher = @@SERVERNAME, @publication_type = 0;",
          "ket_qua": text}
json.dump(result, open(os.path.join(OUT, "q1-replication-output.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(text)
