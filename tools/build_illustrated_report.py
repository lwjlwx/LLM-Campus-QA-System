"""Build a new report using the retained school document and permitted screenshots."""
from __future__ import annotations

import hashlib
import json
import re
from copy import deepcopy
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from lxml import etree

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "report_work"
REFERENCE = WORK / "old_report_reference.docx"
OUTPUT = ROOT / "计算机工程实习报告-李文杰-图文完善版.docx"
EXPECTED_REFERENCE = "c34e51fec142b240222482ff851e2c61a2d9cac63acce7c831ab5d5a3001961b"
assert hashlib.sha256(REFERENCE.read_bytes()).hexdigest() == EXPECTED_REFERENCE
SOURCE = (WORK / "report_content.md").read_text(encoding="utf-8")
SCREENSHOTS = WORK / "screenshots"

doc = Document(REFERENCE)
body = doc._element.body
start_paragraph = next(p for p in doc.paragraphs if "第一部分" in p.text)
start = list(body).index(start_paragraph._p)
preserved_front = [etree.tostring(e, method="c14n") for e in list(body)[:start]]
original_section = etree.tostring(body.sectPr, method="c14n")
heading_pattern = deepcopy(start_paragraph._p)
for element in list(body)[start:]:
    if element.tag != qn("w:sectPr"):
        body.remove(element)


def set_font(run, size=14, bold=False):
    run.font.name = "Times New Roman"
    fonts = run._element.get_or_add_rPr().get_or_add_rFonts()
    fonts.set(qn("w:eastAsia"), "宋体")
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = RGBColor(0, 0, 0)


def add_text(p, text, size=14, bold=False, citations=True):
    pieces = re.split(r"(\[\d+\])", text) if citations else [text]
    for piece in pieces:
        if not piece:
            continue
        run = p.add_run(piece)
        set_font(run, size=size, bold=bold)
        if citations and re.fullmatch(r"\[\d+\]", piece):
            run.font.superscript = True
            run.font.size = Pt(10.5)


def base_paragraph(text="", size=14, bold=False, indent=True):
    p = doc.add_paragraph(style="Normal")
    f = p.paragraph_format
    f.line_spacing = 1.5
    f.space_before = Pt(0)
    f.space_after = Pt(0)
    f.first_line_indent = Pt(28 if indent else 0)
    f.widow_control = True
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    add_text(p, text, size, bold)
    return p


part_count = 0
figure_count = 0
figure_inventory = []
is_reference = False


def heading(text, level):
    global part_count, is_reference
    if level == 1:
        part_count += 1
        is_reference = "参考文献" in text
        element = deepcopy(heading_pattern)
        for child in list(element):
            if child.tag != qn("w:pPr"):
                element.remove(child)
        body.insert(len(body) - 1, element)
        from docx.text.paragraph import Paragraph
        p = Paragraph(element, doc._body)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Pt(0)
        # The retained cover and grading forms already end with a page break.
        p.paragraph_format.page_break_before = part_count > 1
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(9)
        p.paragraph_format.line_spacing = 1.5
        add_text(p, text, 16, True, False)
    else:
        p = base_paragraph(text, size=14, bold=True, indent=False)
        p.paragraph_format.space_before = Pt(8 if level == 2 else 6)
        p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.keep_together = True
    outline = OxmlElement("w:outlineLvl")
    outline.set(qn("w:val"), str(level - 1))
    p._p.get_or_add_pPr().append(outline)


def figure(filename, caption):
    global figure_count
    figure_count += 1
    path = SCREENSHOTS / filename
    assert path.is_file() and path.parent.resolve() == SCREENSHOTS.resolve()
    p = base_paragraph(indent=False)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.line_spacing = 1
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.keep_together = True
    p.add_run().add_picture(str(path), width=Cm(15.45))
    cp = base_paragraph(indent=False)
    cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cp.paragraph_format.line_spacing = 1.15
    cp.paragraph_format.space_after = Pt(6)
    cp.paragraph_format.keep_together = True
    # Do not chain a long explanatory paragraph to the image and caption.
    add_text(cp, f"图3-{figure_count}  {caption}", size=11, citations=False)
    figure_inventory.append({"number": figure_count, "file": filename,
                             "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                             "caption": caption})


for block in re.split(r"\n\s*\n", SOURCE.strip()):
    if block.startswith("#"):
        marker, text = block.split(" ", 1)
        heading(text.strip(), len(marker))
    elif block.startswith("{{figure:"):
        match = re.fullmatch(r"\{\{figure:([^|]+)\|(.+)\}\}", block.strip())
        assert match, block
        figure(*match.groups())
    elif is_reference:
        p = base_paragraph(indent=False)
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.first_line_indent = Pt(-24)
        p.paragraph_format.left_indent = Pt(24)
        p.paragraph_format.space_after = Pt(6)
        p.paragraph_format.keep_together = True
        add_text(p, block, size=12, citations=False)
    else:
        base_paragraph(block)

assert part_count == 5 and figure_count == 21
assert preserved_front == [etree.tostring(e, method="c14n") for e in list(body)[:start]]
assert original_section == etree.tostring(body.sectPr, method="c14n")
stage = WORK / "report_stage.docx"
doc.save(stage)

# Preserve every unaffected package part exactly, including school logo/VML,
# styles, grades, properties, header/footer and opaque legacy components.
allowed = {"word/document.xml", "word/_rels/document.xml.rels", "[Content_Types].xml"}
with ZipFile(REFERENCE) as old, ZipFile(stage) as new, ZipFile(OUTPUT, "w", ZIP_DEFLATED) as out:
    old_names = set(old.namelist())
    for name in old.namelist():
        out.writestr(name, new.read(name) if name in allowed else old.read(name))
    for name in new.namelist():
        if name not in old_names:
            assert name.startswith("word/media/"), name
            out.writestr(name, new.read(name))

with ZipFile(REFERENCE) as old, ZipFile(OUTPUT) as final:
    unchanged = [name for name in old.namelist() if name not in allowed]
    assert all(old.read(name) == final.read(name) for name in unchanged)

final_doc = Document(OUTPUT)
assert len(final_doc.sections) == 1
assert len(final_doc.inline_shapes) == 21
assert len(final_doc.tables) == len(Document(REFERENCE).tables)
counts = {}
for name, pattern in {
    "总体目标": r"# 第一部分(.*?)# 第二部分",
    "背景技术": r"## 一、背景技术(.*?)## 二、应用前景",
    "应用前景": r"## 二、应用前景(.*?)# 第三部分",
    "计划": r"## 一、计划(.*?)## 二、过程",
    "过程": r"## 二、过程(.*?)# 第四部分",
    "实习小结": r"# 第四部分(.*?)# 第五部分",
}.items():
    value = len(re.findall(r"[\u4e00-\u9fff]", re.search(pattern, SOURCE, re.S).group(1)))
    assert value > (1500 if name == "过程" else 500), (name, value)
    counts[name] = value

audit = {
    "output": str(OUTPUT), "counts_chinese_characters": counts,
    "total_chinese_characters": len(re.findall(r"[\u4e00-\u9fff]", SOURCE)),
    "figures": figure_inventory, "references": 10,
    "preserved_parts": len(unchanged), "front_elements_unchanged": start,
    "page_geometry_unchanged": True,
    "screenshot_source": str(SCREENSHOTS),
}
(WORK / "build_audit.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({k:v for k,v in audit.items() if k != "figures"}, ensure_ascii=False))
