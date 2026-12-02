"""Dựng cuốn báo cáo Word trên chính file mẫu của trường (giữ bìa, đầu trang, kiểu chữ).

Chạy: python docs/tools/build_report.py "<Mau Cuon Bao Cao ...docx>" docs/tools/schema.json
`schema.json` là cấu trúc bảng đọc từ database Q1 (cols, pk, fk, trg). Kết quả: docs/QLTTNN-Bao-Cao.docx.
Chạy lại sẽ GHI ĐÈ file Word. Sau khi chạy, mở trong Word rồi bấm Ctrl+A, F9 để cập nhật mục lục.
"""
import copy
import json
import os
import sys

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_COLOR_INDEX
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from report_content import build  # noqa: E402

DOCS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(DOCS, "QLTTNN-Bao-Cao.docx")
FONT = "Times New Roman"
MEMBERS = [("Thái Trung Quốc Hiếu", "N23DVCN020", "Trưởng nhóm"), ("Trần Vũ Minh Khôi", "N23DVCN031", "Thành viên"),
           ("Nguyễn Minh Đức", "N23DVCN013", "Thành viên"), ("Nguyễn Minh Tâm", "N23DVCN053", "Thành viên"),
           ("Phạm Quốc Việt", "N23DVCN062", "Thành viên")]


def set_text(par, text):
    """Thay chữ của đoạn nhưng giữ định dạng của run chữ đầu tiên và mọi hình/ngắt trang."""
    runs = [r for r in par.runs if r.text]
    runs[0].text = text
    for run in runs[1:]:
        run.text = ""


def field(par, instr, placeholder=""):
    for kind, value in (("begin", None), (None, instr), ("separate", None), ("text", placeholder), ("end", None)):
        run = par.add_run()
        if kind == "text":
            run.text = value
        elif kind:
            el = OxmlElement("w:fldChar")
            el.set(qn("w:fldCharType"), kind)
            if kind == "begin":
                el.set(qn("w:dirty"), "true")
            run._r.append(el)
        else:
            el = OxmlElement("w:instrText")
            el.set(qn("xml:space"), "preserve")
            el.text = value
            run._r.append(el)


class Writer:
    def __init__(self, doc):
        self.doc = doc
        self.counters = {"Hình": 0, "Bảng": 0}

    def h(self, level, text):
        return self.doc.add_heading(text, level=level)

    def page(self):
        """Mỗi Heading 1 đã tự sang trang (page_break_before), nên không chèn ngắt trang rời để tránh trang trắng."""

    def p(self, text, bold=False, italic=False, align="justify", indent=True):
        par = self.doc.add_paragraph()
        par.alignment = {"justify": WD_ALIGN_PARAGRAPH.JUSTIFY, "center": WD_ALIGN_PARAGRAPH.CENTER,
                         "left": WD_ALIGN_PARAGRAPH.LEFT}[align]
        fmt = par.paragraph_format
        fmt.space_after, fmt.line_spacing = Pt(6), 1.3
        if indent and align == "justify":
            fmt.first_line_indent = Cm(1)
        self.rich(par, text, bold, italic)
        return par

    def rich(self, par, text, bold=False, italic=False, size=13):
        for i, part in enumerate(text.split("**")):
            if part:
                run = par.add_run(part)
                run.bold, run.italic = bold or i % 2 == 1, italic
                run.font.name, run.font.size = FONT, Pt(size)

    def bullets(self, items):
        for item in items:
            par = self.p("•  " + item, align="justify", indent=False)
            par.paragraph_format.left_indent = Cm(1.2)
            par.paragraph_format.first_line_indent = Cm(-0.5)
            par.paragraph_format.space_after = Pt(3)

    def code(self, text):
        table = self.doc.add_table(rows=1, cols=1)
        self.borders(table)
        par = table.cell(0, 0).paragraphs[0]
        run = par.add_run(text.strip("\n"))
        run.font.name, run.font.size = "Consolas", Pt(10)
        self.shade(table.cell(0, 0), "F2F2F2")
        self.doc.add_paragraph().paragraph_format.space_after = Pt(0)

    def todo(self, code, text):
        """Khung chừa chỗ cho ảnh chụp màn hình còn thiếu."""
        table = self.doc.add_table(rows=1, cols=1)
        self.borders(table)
        cell = table.cell(0, 0)
        par = cell.paragraphs[0]
        par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        par.paragraph_format.space_before = par.paragraph_format.space_after = Pt(24)
        run = par.add_run(f"[CẦN ẢNH {code}] {text}")
        run.font.size, run.font.name = Pt(12), FONT
        run.font.highlight_color = WD_COLOR_INDEX.YELLOW
        self.caption("Hình", text)

    def caption(self, kind, text):
        self.counters[kind] += 1
        par = self.doc.add_paragraph(style="Caption")
        par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        par.add_run(kind + " ")
        field(par, f" SEQ {kind} \\* ARABIC ", str(self.counters[kind]))
        par.add_run(". " + text)

    def img(self, path, text, max_w=15.5, max_h=20.0):
        from docx.image.image import Image
        full = os.path.join(DOCS, path)
        image = Image.from_file(full)
        ratio = image.px_height / image.px_width
        width = min(max_w, max_h / ratio)
        self.doc.add_picture(full, width=Cm(width))
        self.doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
        self.doc.paragraphs[-1].paragraph_format.keep_with_next = True
        self.caption("Hình", text)

    @staticmethod
    def borders(table):
        borders = OxmlElement("w:tblBorders")
        for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
            el = OxmlElement("w:" + edge)
            el.set(qn("w:val"), "single")
            el.set(qn("w:sz"), "4")
            el.set(qn("w:color"), "000000")
            borders.append(el)
        table._tbl.tblPr.append(borders)
        table.alignment = WD_TABLE_ALIGNMENT.CENTER

    @staticmethod
    def shade(cell, color):
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"), "clear")
        shd.set(qn("w:fill"), color)
        cell._tc.get_or_add_tcPr().append(shd)

    def table(self, caption, header, rows, widths=None, size=11):
        if caption:
            self.caption("Bảng", caption)
        table = self.doc.add_table(rows=1 + len(rows), cols=len(header))
        self.borders(table)
        for r, row in enumerate([header] + rows):
            for c, value in enumerate(row):
                cell = table.cell(r, c)
                if widths:
                    cell.width = Cm(widths[c])
                par = cell.paragraphs[0]
                par.paragraph_format.space_after = Pt(0)
                self.rich(par, str(value), bold=r == 0, size=size)
                if r == 0:
                    self.shade(cell, "D9E2F3")
        head = OxmlElement("w:tblHeader")
        table.rows[0]._tr.get_or_add_trPr().append(head)
        self.doc.add_paragraph().paragraph_format.space_after = Pt(0)


def main(template, schema_path):
    doc = Document(template)
    body = doc.element.body
    pars = doc.paragraphs
    start = next(i for i, p in enumerate(pars) if p.text.strip() == "MỤC LỤC")
    first_removed = pars[start]._p
    removing = False
    for el in list(body.iterchildren()):
        removing = removing or el is first_removed
        if removing and el.tag != qn("w:sectPr"):
            body.remove(el)

    def find(prefix):
        return next(p for p in doc.paragraphs if p.text.strip().startswith(prefix))

    set_text(find("ĐỀ TÀI:"), "ĐỀ TÀI: QUẢN LÝ TRUNG TÂM ĐÀO TẠO NGOẠI NGỮ")
    set_text(find("Môn học:"), "Môn học: Cơ sở dữ liệu phân tán")
    teacher = find("Giảng viên hướng dẫn:")
    set_text(teacher, "Giảng viên hướng dẫn: ThS. Phan Nghĩa Hiệp")
    class_line = copy.deepcopy(teacher._p)
    teacher._p.addprevious(class_line)
    set_text(type(teacher)(class_line, teacher._parent), "Lớp: D23VHCNHT01-N")
    slots = [p for p in doc.paragraphs if p.text.strip().startswith("<Họ tên thành viên")]
    template_line = copy.deepcopy(slots[0]._p)
    for extra in slots[1:]:
        extra._p.getparent().remove(extra._p)
    anchor = slots[0]
    for index, (name, code, role) in enumerate(MEMBERS):
        if index:
            clone = copy.deepcopy(template_line)
            anchor._p.addnext(clone)
            anchor = type(anchor)(clone, anchor._parent)
        style_run = next(r for r in anchor.runs if r.text)
        rpr = copy.deepcopy(style_run._r.rPr)
        for r in list(anchor.runs):
            r._r.getparent().remove(r._r)
        stops = anchor.paragraph_format.tab_stops
        stops.clear_all()
        left = anchor.paragraph_format.left_indent or 0
        stops.add_tab_stop(left + Cm(7))
        stops.add_tab_stop(left + Cm(11))
        new = anchor.add_run(f"{name}\t{code}\t{role}")
        if rpr is not None:
            new._r.insert(0, rpr)
    for p in doc.paragraphs:
        if p.text.strip().startswith("TP.HCM"):
            set_text(p, "TP.HCM, tháng 12/2026")
    # "TP.HCM" có thể nằm trong khung chữ; thay cả ở mức nút văn bản
    for node in body.iter(qn("w:t")):
        if node.text and "…....." in node.text:
            node.text = node.text.replace("….....", "12")
    for section in doc.sections:
        for part in (section.header, section.first_page_header):
            for node in part._element.iter(qn("w:t")):
                if node.text:
                    node.text = node.text.replace("<Tên môn học>", "Cơ sở dữ liệu phân tán").replace("Tên môn học", "Cơ sở dữ liệu phân tán")

    normal = doc.styles["Normal"]
    normal.font.name, normal.font.size = FONT, Pt(13)
    for name, size in (("Heading 1", 16), ("Heading 2", 14), ("Heading 3", 13), ("Heading 4", 13)):
        style = doc.styles[name]
        style.font.name, style.font.size, style.font.color.rgb = FONT, Pt(size), RGBColor(0, 0, 0)
        style.font.bold = True
    doc.styles["Heading 1"].paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.styles["Heading 1"].paragraph_format.page_break_before = True
    # bìa mẫu chỉ chừa chỗ cho 3 thành viên: bỏ bớt dòng trống để đủ 5 người vẫn nằm trọn một trang
    empty = [p for p in doc.paragraphs if not p.text.strip()
             and not any(n.tag in (qn("w:drawing"), qn("w:br"), qn("w:pict"), qn("w:sectPr")) for n in p._p.iter())]
    for par in empty[-5:]:
        par._p.getparent().remove(par._p)
    if "Caption" not in [s.name for s in doc.styles]:
        caption = doc.styles.add_style("Caption", 1)
        caption.base_style = normal
    cap = doc.styles["Caption"]
    cap.font.name, cap.font.size, cap.font.italic = FONT, Pt(12), True

    writer = Writer(doc)
    build(writer, json.load(open(schema_path, encoding="utf-8")), field)
    settings = doc.settings.element
    update = OxmlElement("w:updateFields")
    update.set(qn("w:val"), "true")
    settings.append(update)
    doc.save(OUT)
    print("Đã tạo", OUT, writer.counters)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
