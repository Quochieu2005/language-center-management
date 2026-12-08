"""Kết xuất q1-command-output.json thành ảnh PNG E-3.3-01-Q1.png và E-3.1-02-Q1.png. Chạy bằng python hệ thống (có Playwright).

Mỗi ảnh có dải nhãn ở đầu: đây là KẾT QUẢ LỆNH ĐƯỢC GHI LẠI, không phải ảnh chụp màn hình SSMS/PowerShell, để báo cáo không ghi nhầm.
"""
import html
import json
import os

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.abspath(os.path.join(HERE, "..", "ANH-BAO-CAO"))
data = json.load(open(os.path.join(OUT, "q1-command-output.json"), encoding="utf-8"))
# Ảnh kết quả lệnh đặt vào thư mục riêng để không ghi đè ảnh SSMS thật cùng mã trong ANH-BAO-CAO
IMG = os.path.join(OUT, "_ket-qua-lenh")
os.makedirs(IMG, exist_ok=True)
BANNER = "KẾT QUẢ LỆNH ĐƯỢC GHI LẠI từ lần chạy thật lúc {when} trên máy Q1; không phải ảnh chụp màn hình SSMS hay PowerShell"
CSS = ("body{margin:0;background:#0d1117;color:#e6edf3;font:14px/1.5 Consolas,'Cascadia Mono',monospace}.b{background:#7c2d12;color:#fed7aa;padding:8px 16px;font:12px "
       "'Segoe UI',sans-serif}.w{padding:16px 20px}h2{font:600 15px 'Segoe UI',sans-serif;color:#93c5fd;margin:14px 0 6px}pre{margin:0 0 10px;white-space:pre-wrap;"
       "background:#161b22;border:1px solid #30363d;border-radius:6px;padding:10px 12px}.cmd{color:#fbbf24}")


def page(title, blocks):
    body = "".join(f"<h2>{html.escape(h)}</h2><pre class='cmd'>{html.escape(c)}</pre><pre>{html.escape(r)}</pre>" for h, c, r in blocks)
    return (f"<html><head><meta charset='utf-8'><style>{CSS}</style></head><body><div class='b'>{html.escape(BANNER.format(when=data['chay_luc']))}</div>"
            f"<div class='w'><div style='font:600 17px Segoe UI,sans-serif;margin-bottom:6px'>{html.escape(title)}</div>{body}</div></body></html>")


shots = {
    "E-3.3-01-Q1.png": ("Q1: phiên bản SQL Server và danh sách bảng (Query A)", [("Query A trên QLTTNN_Q1", data["query_a"]["lenh"], data["query_a"]["ket_qua"])]),
    "E-3.1-02-Q1.png": ("Q1: kiểm tra cổng 1433 tới các site khác", [(f"Tới {s}", c, r) for s, c, r in data["ket_noi"]]),
}
with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    for name, (title, blocks) in shots.items():
        pg = browser.new_page(viewport={"width": 1100, "height": 400}, device_scale_factor=1.5)
        pg.set_content(page(title, blocks))
        pg.screenshot(path=os.path.join(IMG, name), full_page=True)
        pg.close()
        print("da tao", name)
    browser.close()
