"""Chèn ảnh bằng chứng vào các khung `[CẦN ẢNH <mã>]` của file Word, SỬA TẠI CHỖ (không dựng lại nên giữ nguyên chỉnh sửa tay).

Chạy: python docs/tools/insert_images.py [file.docx] [thư-mục-ảnh]
Mặc định: docs/QLTTNN-Bao-Cao.docx và docs/evidence/ANH-BAO-CAO/.
Ảnh đặt tên `<mã>-<hậu tố>.png|jpg` (ví dụ `E-3.1-01-Q1.png`, `E-3.3-00-01.png`) hoặc `<mã>.png`. Khung có ít nhất một ảnh sẽ được thay;
khung chưa có ảnh được giữ nguyên. Mục đã chèn ảnh trước đó mà có tệp mới cùng mã (ví dụ cơ sở khác gửi sau) thì
ảnh mới được đặt ngay dưới ảnh cuối của mục; nhận ra ảnh đã chèn theo tên tệp ghi trong file Word. Hậu tố là mã cơ sở (Q1, Q7, TD) thì thêm dòng chú thích "Cơ sở ...". Chú thích hình (Hình n) giữ nguyên.
Chạy lại an toàn: ảnh đã có trong file Word không chèn lần nữa. Cần python-docx. Mở Word rồi Ctrl+A, F9 để cập nhật mục lục và danh mục hình.
"""
import glob
import os
import re
import sys

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.image.image import Image
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

DOCS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXT = ("png", "jpg", "jpeg")
SITES = {"Q1", "Q7", "TD"}
# Chú thích thay thế khi ảnh thật không đúng với chữ chừa sẵn trong khung (ví dụ ảnh là thuộc tính của đối tượng đã có, không phải màn hình tạo mới)
CAPTIONS = {
    "E-3.6-00": "Thuộc tính Publication PUB_QLTTNN_MonHoc tại Q1: General, Articles, Filter Rows, Snapshot, FTP Snapshot, Subscription Options, Publication Access List, Agent Security",
}


def images_for(code, folder):
    found = []
    for ext in EXT:
        found += glob.glob(os.path.join(folder, f"{code}-*.{ext}")) + glob.glob(os.path.join(folder, f"{code}.{ext}"))
    # Bản chụp lại trong VS Code trùng nội dung với ảnh chính (xem ANH-BAO-CAO/README.md) nên không đưa vào báo cáo
    found = [p for p in found if "-vscode" not in os.path.basename(p).lower()]
    return sorted(set(found), key=lambda p: os.path.basename(p).lower())


def new_blocks(doc, code, files, many):
    """Tạo lần lượt đoạn chú thích cơ sở (nếu có) và đoạn ảnh ở cuối tài liệu; nơi gọi dời chúng tới đúng vị trí."""
    for file in files:
        suffix = os.path.splitext(os.path.basename(file))[0][len(code) + 1:].upper()
        if suffix in SITES:
            label = doc.add_paragraph()
            label.alignment = WD_ALIGN_PARAGRAPH.CENTER
            label.paragraph_format.keep_with_next = True
            run = label.add_run(f"Cơ sở {suffix}")
            run.italic, run.font.size = True, Pt(11)
            yield label._p
        image = Image.from_file(file)
        ratio = image.px_height / image.px_width
        width = min(15.5, (9.0 if many else 14.0) / ratio)
        doc.add_picture(file, width=Cm(width))
        pic = doc.paragraphs[-1]
        # Hai tệp trùng nội dung dùng chung một ảnh nên python-docx không giữ đúng tên; ghi lại để lần sau nhận ra
        for node in pic._p.iter(qn("pic:cNvPr")):
            node.set("name", os.path.basename(file))
        pic.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pic.paragraph_format.keep_with_next = True
        yield pic._p


def main(path, folder):
    doc = Document(path)
    done, kept = [], []

    # Mục đã có ảnh: thêm những tệp chưa nằm trong file Word ngay dưới ảnh cuối của mục đó
    shown, last = set(), {}
    for paragraph in doc.element.body.iter(qn("w:p")):
        for node in paragraph.iter(qn("pic:cNvPr")):
            name = node.get("name", "")
            shown.add(name.lower())
            match = re.match(r"(E-\d+\.\d+-\d+)[-.]", name, re.IGNORECASE)
            if match:
                last[match.group(1).upper()] = paragraph
    for code, anchor in last.items():
        files = [f for f in images_for(code, folder) if os.path.basename(f).lower() not in shown]
        if not files:
            continue
        for block in new_blocks(doc, code, files, True):
            anchor.addnext(block)
            anchor = block
        done.append((code, len(files)))

    # Mục còn khung chờ ảnh
    for table in list(doc.tables):
        if len(table.rows) != 1 or len(table.columns) != 1:
            continue
        match = re.match(r"\[CẦN ẢNH ([\w.\-]+)\]", table.cell(0, 0).text.strip())
        if not match:
            continue
        code = match.group(1)
        files = images_for(code, folder)
        if not files:
            kept.append(code)
            continue
        for block in new_blocks(doc, code, files, len(files) > 1):
            table._tbl.addprevious(block)
        caption = table._tbl.getnext()
        if code in CAPTIONS and caption is not None and caption.tag.endswith("}p"):
            runs = [r for r in caption.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t")]
            if runs:
                runs[-1].text = ". " + CAPTIONS[code]
        table._tbl.getparent().remove(table._tbl)
        done.append((code, len(files)))
    doc.save(path)
    print("Đã chèn:", done or "không có")
    print("Còn thiếu ảnh:", kept or "không")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(DOCS, "QLTTNN-Bao-Cao.docx"),
         sys.argv[2] if len(sys.argv) > 2 else os.path.join(DOCS, "evidence", "ANH-BAO-CAO"))
