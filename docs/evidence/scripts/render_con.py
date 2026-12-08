"""Kết xuất results.json của real_con.py thành ảnh E-3.7-03.png (kết quả lệnh, không phải ảnh SSMS). Chạy bằng python hệ thống (có Playwright)."""
import html, json, os, sys
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.abspath(__file__))
RUN = sys.argv[1]
OUT = os.path.abspath(os.path.join(HERE, "..", "ANH-BAO-CAO"))
d = json.load(open(os.path.join(HERE, "..", "TC-CON-01", RUN, "results.json"), encoding="utf-8"))
a, b, c = d["A_overlap"], d["B_rounds"], d["C_many"]
yn = lambda v: "ĐẠT" if v else "KHÔNG ĐẠT"
rows = [
 ("A. Hai phiên tranh chỗ cuối", f"lớp {a['class']} (sức chứa 1)"),
 ("  Phiên 1 (T1, bắt đầu 0.0s)", f"{a['t1']['outcome']} sau {a['t1']['seconds']}s (giữ khóa lớp 2s)"),
 ("  Phiên 2 (T2, bắt đầu 0.5s)", f"{a['t2']['outcome']} sau {a['t2']['seconds']}s: {a['t2']['error']} - {a['t2']['message']}"),
 ("  T2 có chờ T1", str(a["t2_waited_for_t1"])),
 ("  Sau cùng", f"si_so_hien_tai={a['final_state']['stored_count']}, DangKy={a['final_state']['enrollments']}, HocPhi={a['final_state']['tuition_rows']}, khớp={a['final_state']['consistent']}"),
 ("B. 10 vòng, mỗi vòng 2 phiên, 1 chỗ", f"đúng 1 thành công/vòng: {b['exactly_one_success_each_round']}; không vượt sức chứa: {b['no_overbooking']}; số liệu khớp: {b['counts_consistent']}"),
 ("C. 12 phiên cùng lúc, 5 chỗ", f"thành công {c['successes']}, bị từ chối {c['rejections']}; si_so={c['final_state']['stored_count']}, DangKy={c['final_state']['enrollments']}, HocPhi={c['final_state']['tuition_rows']}"),
 ("Kết luận kịch bản", yn(d["verdict"])),
]
body = "".join(f"<tr><td>{html.escape(k)}</td><td>{html.escape(v)}</td></tr>" for k, v in rows)
env = d["environment"]
css = ("body{margin:0;background:#0d1117;color:#e6edf3;font:14px/1.5 Consolas,monospace}.b{background:#7c2d12;color:#fed7aa;padding:8px 16px;font:12px 'Segoe UI',sans-serif}"
       ".w{padding:16px 20px}table{border-collapse:collapse;width:100%}td{border:1px solid #30363d;padding:6px 10px;white-space:pre-wrap;vertical-align:top}td:first-child{color:#93c5fd;width:300px}")
page = (f"<html><head><meta charset='utf-8'><style>{css}</style></head><body><div class='b'>KẾT QUẢ LỆNH ĐƯỢC GHI LẠI từ lần chạy thật lúc {html.escape(d['run_at'])} "
        f"(site {env['site']}, CSDL {env['database']}); không phải ảnh chụp màn hình SSMS</div><div class='w'>"
        f"<div style='font:600 17px Segoe UI,sans-serif;margin-bottom:8px'>TC-CON-01: đăng ký đồng thời vào lớp còn một chỗ (register_student_to_class)</div><table>{body}</table></div></body></html>")
with sync_playwright() as p:
    br = p.chromium.launch(headless=True)
    pg = br.new_page(viewport={"width": 1400, "height": 300}, device_scale_factor=1.5)
    pg.set_content(page); pg.screenshot(path=os.path.join(OUT, "E-3.7-03.png"), full_page=True); br.close()
print("da tao E-3.7-03.png")
