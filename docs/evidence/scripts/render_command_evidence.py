"""Kết xuất command-output.json (do q7_command_evidence.py tạo) thành ảnh PNG nền tối. Chạy bằng python hệ thống (có Playwright).

Mỗi ảnh có dải nhãn ở đầu: đây là KẾT QUẢ LỆNH ĐƯỢC GHI LẠI, không phải ảnh chụp màn hình SSMS/Terminal, để báo cáo không ghi nhầm.
"""
import html
import json
import os

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
OUT = os.path.join(ROOT, "docs", "evidence", "Q7-MSDTC", "2026-11-30")
data = json.load(open(os.path.join(OUT, "command-output.json"), encoding="utf-8"))

BANNER = "KẾT QUẢ LỆNH ĐƯỢC GHI LẠI từ lần chạy thật lúc {when} trên máy Q1; không phải ảnh chụp màn hình SSMS hay Terminal"
CSS = ("body{margin:0;background:#0d1117;color:#e6edf3;font:14px/1.5 Consolas,'Cascadia Mono',monospace}.b{background:#7c2d12;color:#fed7aa;padding:8px 16px;font:12px "
       "'Segoe UI',sans-serif}.w{padding:16px 20px}h2{font:600 15px 'Segoe UI',sans-serif;color:#93c5fd;margin:14px 0 6px}pre{margin:0 0 10px;white-space:pre-wrap;"
       "background:#161b22;border:1px solid #30363d;border-radius:6px;padding:10px 12px}.ok{color:#86efac}.cmd{color:#fbbf24}")


def page(title, blocks):
    body = "".join(f"<h2>{html.escape(h)}</h2><pre class='cmd'>{html.escape(c)}</pre><pre>{html.escape(r)}</pre>" for h, c, r in blocks)
    return (f"<html><head><meta charset='utf-8'><style>{CSS}</style></head><body><div class='b'>{html.escape(BANNER.format(when=data['chay_luc']))}</div>"
            f"<div class='w'><div style='font:600 17px Segoe UI,sans-serif;margin-bottom:6px'>{html.escape(title)}</div>{body}</div></body></html>")


shots = {
    "ls-q7-cau-hinh-va-doc.png": ("Linked Server LS_Q7 trên Q1: cấu hình và đọc dữ liệu Q7", [
        ("Cấu hình", data["cau_hinh"]["lenh"], data["cau_hinh"]["ket_qua"]),
        ("Đọc dữ liệu Q7 qua LS_Q7", data["doc_qua_ls"]["lenh"], data["doc_qua_ls"]["ket_qua"])]),
    "ls-q7-giao-dich-phan-tan.png": ("Giao dịch phân tán Q1 → Q7 qua LS_Q7 (MS DTC)", [
        ("BEGIN DISTRIBUTED TRANSACTION", data["dtc"]["lenh"], data["dtc"]["ket_qua"])]),
    "schema-diff-q7-terminal.png": ("Đối soát schema Q7 so với Q1 (schema_diff.py)", [
        ("schema_diff", data["schema_diff"]["lenh"], data["schema_diff"]["ket_qua"])]),
}
with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    for name, (title, blocks) in shots.items():
        page_obj = browser.new_page(viewport={"width": 1100, "height": 400}, device_scale_factor=1.5)
        page_obj.set_content(page(title, blocks))
        page_obj.screenshot(path=os.path.join(OUT, name), full_page=True)
        page_obj.close()
        print("da tao", name)
    browser.close()
