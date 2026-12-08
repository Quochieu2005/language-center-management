"""Kết xuất q1-replication-output.json thành ảnh E-3.6-01-02.png. Chạy bằng python hệ thống (có Playwright).

Ảnh có dải nhãn ở đầu: đây là KẾT QUẢ LỆNH ĐƯỢC GHI LẠI, không phải ảnh chụp màn hình Replication Monitor, để báo cáo không ghi nhầm.
"""
import html
import json
import os

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.abspath(os.path.join(HERE, "..", "ANH-BAO-CAO"))
data = json.load(open(os.path.join(OUT, "q1-replication-output.json"), encoding="utf-8"))
BANNER = "KẾT QUẢ LỆNH ĐƯỢC GHI LẠI từ lần chạy thật lúc {when} trên máy Q1; không phải ảnh chụp màn hình Replication Monitor"
NOTE = ("Giải thích trạng thái: 4 = Idle (đang rảnh, đã đồng bộ); 5 = Retrying (đang thử lại vì Subscriber chưa kết nối được). "
        "Cột warning = 0: SQL Server không đặt cảnh báo. Subscriber đang Retrying sẽ tự đồng bộ tiếp khi máy đó bật lại.")
CSS = ("body{margin:0;background:#0d1117;color:#e6edf3;font:14px/1.5 Consolas,'Cascadia Mono',monospace}.b{background:#7c2d12;color:#fed7aa;padding:8px 16px;font:12px "
       "'Segoe UI',sans-serif}.w{padding:16px 20px}h2{font:600 15px 'Segoe UI',sans-serif;color:#93c5fd;margin:14px 0 6px}pre{margin:0 0 10px;white-space:pre;overflow:hidden;"
       "background:#161b22;border:1px solid #30363d;border-radius:6px;padding:10px 12px}.cmd{color:#fbbf24}.n{font:13px 'Segoe UI',sans-serif;color:#9ca3af}")
page_html = (f"<html><head><meta charset='utf-8'><style>{CSS}</style></head><body><div class='b'>{html.escape(BANNER.format(when=data['chay_luc']))}</div>"
             f"<div class='w'><div style='font:600 17px Segoe UI,sans-serif;margin-bottom:6px'>Q1: trạng thái các Subscription của publication MonHoc</div>"
             f"<h2>Lệnh</h2><pre class='cmd'>{html.escape(data['lenh'])}</pre><h2>Kết quả</h2><pre>{html.escape(data['ket_qua'])}</pre>"
             f"<div class='n'>{html.escape(NOTE)}</div></div></body></html>")
with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    pg = browser.new_page(viewport={"width": 1500, "height": 400}, device_scale_factor=1.5)
    pg.set_content(page_html)
    pg.screenshot(path=os.path.join(OUT, "E-3.6-01-02.png"), full_page=True)
    browser.close()
print("da tao E-3.6-01-02.png")
