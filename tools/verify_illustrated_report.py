"""Verify report sources, template preservation and permitted screenshot inventory."""
import hashlib
import json
import re
import sys
from pathlib import Path
from zipfile import ZipFile

from docx import Document
from lxml import etree
from pypdf import PdfReader

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
root = Path(__file__).resolve().parents[1]
work = root / "report_work"
report = root / "计算机工程实习报告-李文杰-图文完善版.docx"
reference = work / "old_report_reference.docx"

originals = {
    "计算机工程实习报告模板.doc": "bbc5b1aaee6b43571360f20f39555043c7f4276986580f973e35e7685c899e5a",
    "计算机工程实习报告-李文杰.doc": "c6c5780ac6246496200ea1aa10e7293cb03b0bf4263c31ebf8bbf01f27215a6f",
    "report_work/old_report_reference.docx": "c34e51fec142b240222482ff851e2c61a2d9cac63acce7c831ab5d5a3001961b",
    "report_work/template_reference.docx": "7d1b1227955281df681fbb4fbd675d91cf450a82d4517bbd89736e6af55d71aa",
}
for filename, expected in originals.items():
    assert hashlib.sha256((root / filename).read_bytes()).hexdigest() == expected, filename

old_doc = Document(reference)
new_doc = Document(report)

def front(d):
    result = []
    for e in d._element.body:
        if "第一部分" in "".join(e.itertext()):
            break
        result.append(etree.tostring(e, method="c14n"))
    return result

assert front(old_doc) == front(new_doc)
assert old_doc.sections[0]._sectPr.xml == new_doc.sections[0]._sectPr.xml
assert len(old_doc.tables) == len(new_doc.tables) == 4
assert len(new_doc.inline_shapes) == 21
assert len([r for p in new_doc.paragraphs for r in p.runs if r.font.superscript]) >= 10

with ZipFile(reference) as old, ZipFile(report) as new:
    changed = [name for name in old.namelist() if old.read(name) != new.read(name)]
    assert set(changed) <= {"word/document.xml", "word/_rels/document.xml.rels", "[Content_Types].xml"}
    added = set(new.namelist()) - set(old.namelist())
    assert len(added) == 21 and all(n.startswith("word/media/") for n in added)
    hashes = {hashlib.sha256(new.read(name)).hexdigest() for name in added}
    permitted = {hashlib.sha256(p.read_bytes()).hexdigest() for p in (work / "screenshots").glob("*.png")}
    assert hashes == permitted, "Inserted photographs differ from screenshots folder"
    text = new.read("word/document.xml").decode("utf-8")
    assert not re.search(r"sk-[a-zA-Z0-9]{20,}", text)
    assert "{{figure:" not in text

audit = json.loads((work / "build_audit.json").read_text(encoding="utf-8"))
pdf = PdfReader(work / "final_report.pdf")
assert len(pdf.pages) == 40
assert len(list((work / "qa-v2").glob("page-*.png"))) == 40
figure_pages = []
for i, page in enumerate(pdf.pages):
    if i >= 3:
        assert len(page.images) <= 1
    t = page.extract_text()
    if page.images and i >= 3:
        compact = re.sub(r"\s+", "", t)
        captions = [f for f in audit["figures"]
                    if re.sub(r"\s+", "", f"图3-{f['number']}{f['caption']}") in compact]
        assert len(captions) == 1, f"Unexpected caption count on page {i+1}"
        figure_pages.append({"figure": captions[0]["number"], "page": i+1})
assert [p["figure"] for p in figure_pages] == list(range(1, 22))

audit.update({
    "native_render_pages": 40,
    "all_pages_visually_reviewed": list(range(1, 41)),
    "visual_findings": "封面及评定表保留；正文与截图无裁切重叠；21张图与图题同页；参考文献上标引用；已调整复习计划图前分页空白。",
    "originals_unchanged": True,
    "only_permitted_screenshots_inserted": True,
    "caption_page_map": figure_pages,
    "changed_package_parts": changed,
    "final_sha256": hashlib.sha256(report.read_bytes()).hexdigest(),
})
(work / "final_audit.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({"pages":40,"screenshots":21,"chinese_characters":audit["total_chinese_characters"],
                  "originals_unchanged":True,"only_screenshots_folder":True,
                  "docx_bytes":report.stat().st_size},ensure_ascii=False))
