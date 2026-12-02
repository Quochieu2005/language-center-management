"""Xuất các sơ đồ Mermaid sang PNG nền TRẮNG để in trong báo cáo (docs/diagrams/in/). Chạy: python docs/diagrams/tools/render_print.py"""
import os
import re

from playwright.sync_api import sync_playwright

DIR = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
OUT = os.path.join(DIR, "in")
NAMES = ["erd-nghiep-vu", "erd-chuyen-co-so", "erd-xac-thuc", "erd-phu-tro", "bo-tri-vat-ly", "kien-truc"]
ESM = "https://cdn.jsdelivr.net/npm/mermaid@11.4.1/dist/mermaid.esm.min.mjs"
ELK = "https://cdn.jsdelivr.net/npm/@mermaid-js/layout-elk@0.1.7/dist/mermaid-layout-elk.esm.min.mjs"
THEME = {"background": "#ffffff", "primaryColor": "#f3f4f6", "primaryBorderColor": "#374151", "primaryTextColor": "#111827",
         "lineColor": "#374151", "textColor": "#111827", "edgeLabelBackground": "#ffffff", "clusterBkg": "#fafafa",
         "clusterBorder": "#9ca3af", "titleColor": "#111827", "fontFamily": "Arial, sans-serif"}
CSS = ".edgeLabel, .edgeLabel p, .edgeLabel span {color:#111827 !important; background-color:#ffffff !important;}"

os.makedirs(OUT, exist_ok=True)
with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    for name in NAMES:
        src = open(os.path.join(DIR, name + ".mmd"), encoding="utf-8").read()
        elk = src.lstrip().startswith("%%elk")
        # màu nền tối của bản xem trên màn hình đổi thành nền nhạt, chữ đen
        src = re.sub(r"classDef (\w+) fill:#\w+,stroke:(#\w+),color:#\w+", r"classDef \1 fill:#f9fafb,stroke:\2,color:#111827", src)
        src = src.replace("<br/>(theo kết nối đang cấu hình 26/11/2026)", "").replace(" (theo kết nối đang cấu hình 26/11/2026)", "")
        page = browser.new_page(viewport={"width": 1800, "height": 1200}, device_scale_factor=2)
        page.set_content("<html><body style='margin:0;background:#fff'><div id='out' style='padding:16px;display:inline-block'></div></body></html>")
        page.evaluate("""async ([src, theme, css, esm, elkUrl, useElk]) => {
            const mermaid = (await import(esm)).default;
            if (useElk) mermaid.registerLayoutLoaders((await import(elkUrl)).default);
            mermaid.initialize({layout: useElk ? 'elk' : 'dagre', startOnLoad: false, theme: 'base', themeVariables: theme, themeCSS: css,
                securityLevel: 'loose', flowchart: {htmlLabels: true, useMaxWidth: false, nodeSpacing: 40, rankSpacing: 60}});
            document.getElementById('out').innerHTML = (await mermaid.render('d', src)).svg;
        }""", [src, THEME, CSS, ESM, ELK, elk])
        box = page.locator("#out").bounding_box()
        page.set_viewport_size({"width": int(box["width"]) + 40, "height": int(box["height"]) + 40})
        page.locator("#out").screenshot(path=os.path.join(OUT, name + ".png"))
        print(name, round(box["width"]), "x", round(box["height"]))
        page.close()
    browser.close()
