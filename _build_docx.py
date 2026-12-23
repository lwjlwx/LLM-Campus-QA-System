# -*- coding: utf-8 -*-
"""用 python-docx 从零重建《计算机工程实习报告》.docx（绕开 Word/WPS COM）。"""
import re
import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from docx import Document
from docx.shared import Pt, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn

# ---- 从 _fill_doc.py 读取内容（只 exec 内容定义部分，不执行 Word COM）----
src = open("_fill_doc.py", encoding="utf-8").read()
head = src.split("word = win32com.client", 1)[0]
ns = {}
exec(compile(head, "_fill_doc.py", "exec"), ns)

NAME = ns["NAME"]
CONTENT_OVERALL = ns["CONTENT_OVERALL"]
CONTENT_BG = ns["CONTENT_BG"]
CONTENT_PROSPECT = ns["CONTENT_PROSPECT"]
CONTENT_PLAN = ns["CONTENT_PLAN"]
CONTENT_PROCESS = ns["CONTENT_PROCESS"]
CONTENT_SUMMARY = ns["CONTENT_SUMMARY"]
REFS = ns["REFS"]

# ---- 字体工具 ----
def set_font(run, cn="宋体", en="Times New Roman", size=12, bold=False):
    run.font.name = en
    run.font.size = Pt(size)
    run.font.bold = bold
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.get_or_add_rFonts()
    rFonts.set(qn("w:ascii"), en)
    rFonts.set(qn("w:hAnsi"), en)
    rFonts.set(qn("w:eastAsia"), cn)


def add_para(doc, text="", cn="宋体", en="Times New Roman", size=12, bold=False,
             align=None, indent_chars=0, line_spacing=1.5, space_after=0, space_before=0, sup_cites=True):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.line_spacing = line_spacing
    pf.space_after = Pt(space_after)
    pf.space_before = Pt(space_before)
    if align is not None:
        p.alignment = align
    if indent_chars:
        pf.first_line_indent = Pt(size * indent_chars)
    if text:
        for part in re.split(r"(\[\d\])", text):
            if part == "":
                continue
            run = p.add_run(part)
            set_font(run, cn, en, size, bold)
            if sup_cites and re.fullmatch(r"\[\d\]", part):
                run.font.superscript = True
    return p


def add_heading(doc, text, size=14, cn="黑体", space_before=12, space_after=6):
    return add_para(doc, text, cn=cn, size=size, bold=False,
                    align=WD_ALIGN_PARAGRAPH.CENTER, space_before=space_before, space_after=space_after)


def set_cell(cell, text, size=10.5, bold=False, align=WD_ALIGN_PARAGRAPH.CENTER, cn="宋体"):
    cell.text = ""
    lines = str(text).split("\n")
    for i, line in enumerate(lines):
        p = cell.paragraphs[0] if i == 0 else cell.add_paragraph()
        p.alignment = align
        run = p.add_run(line)
        set_font(run, cn=cn, size=size, bold=bold)


# ---- 新建文档 ----
doc = Document()
sec = doc.sections[0]
sec.top_margin = Cm(2.54)
sec.bottom_margin = Cm(2.54)
sec.left_margin = Cm(3.0)
sec.right_margin = Cm(3.0)

# ============ 封面 ============
for _ in range(3):
    add_para(doc, "")
add_para(doc, "计算机学院", cn="黑体", size=16, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=6)
add_para(doc, "计算机科学与技术专业", cn="黑体", size=16, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=24)
add_para(doc, "《计算机工程实习》报告", cn="黑体", size=22, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=36)
for _ in range(2):
    add_para(doc, "")

cover = [
    ("姓  名", NAME),
    ("学  号", "2023********"),
    ("指导教师", "***"),
    ("实习地点", ""),
    ("实习时间", "2026年10月5日至2026年10月16日"),
]
t0 = doc.add_table(rows=len(cover), cols=2)
t0.style = "Table Grid"
t0.alignment = WD_TABLE_ALIGNMENT.CENTER
for i, (k, v) in enumerate(cover):
    set_cell(t0.cell(i, 0), k, size=14, bold=False, align=WD_ALIGN_PARAGRAPH.CENTER)
    set_cell(t0.cell(i, 1), v, size=14, bold=False, align=WD_ALIGN_PARAGRAPH.CENTER)
    t0.cell(i, 0).width = Cm(4.5)
    t0.cell(i, 1).width = Cm(9.0)

doc.add_page_break()

# ============ 成绩评定标准 ============
add_heading(doc, "计算机工程实习成绩评定标准", size=15)

t1 = doc.add_table(rows=7, cols=4)
t1.style = "Table Grid"
t1.cell(0, 0).merge(t1.cell(1, 0))
t1.cell(0, 1).merge(t1.cell(0, 2))
t1.cell(0, 3).merge(t1.cell(1, 3))
set_cell(t1.cell(0, 0), "毕业要求", bold=True)
set_cell(t1.cell(0, 1), "考核与评价方式及成绩比例（%）", bold=True)
set_cell(t1.cell(0, 3), "成绩比例（%）", bold=True)
set_cell(t1.cell(1, 1), "系统演示", bold=True)
set_cell(t1.cell(1, 2), "实习报告", bold=True)

t1_data = [
    ["实习目标1\n4.4 能正确采集、整理实验数据，对实验结果进行分析和解释，获得合理有效结论。", "20", "/", "20"],
    ["实习目标2\n5.3 能够开发、选择与使用恰当的技术、资源、现代工程工具和信息技术工具，对计算机领域复杂工程问题进行预测与模拟，并能够分析其局限性。", "30", "/", "30"],
    ["实习目标3\n11.2 了解计算机工程及产品的成本构成，理解其中涉及的工程管理与经济决策问题。", "/", "30", "30"],
    ["实习目标4\n12.2 具有自主学习的能力、创新意识和开拓精神，包括对技术问题的理解能力，归纳总结的能力，提出问题的能力和解决问题的能力等。", "/", "20", "20"],
    ["合计", "50", "50", "100"],
]
for r, row in enumerate(t1_data, start=2):
    for c, val in enumerate(row):
        align = WD_ALIGN_PARAGRAPH.LEFT if c == 0 else WD_ALIGN_PARAGRAPH.CENTER
        bold = (r == 6)
        set_cell(t1.cell(r, c), val, size=10.5, bold=bold, align=align)

doc.add_page_break()

# ============ 成绩评定表 ============
add_heading(doc, "计算机工程实习成绩评定表", size=15)

t2 = doc.add_table(rows=7, cols=4)
t2.style = "Table Grid"
t2.cell(0, 0).merge(t2.cell(1, 0))
t2.cell(0, 1).merge(t2.cell(0, 2))
t2.cell(0, 3).merge(t2.cell(1, 3))
set_cell(t2.cell(0, 0), "毕业要求", bold=True)
set_cell(t2.cell(0, 1), "考核与评价方式及成绩比例（%）", bold=True)
set_cell(t2.cell(0, 3), "成绩比例（%）", bold=True)
set_cell(t2.cell(1, 1), "系统演示", bold=True)
set_cell(t2.cell(1, 2), "实习报告", bold=True)

t2_data = [
    ["实习目标1", "", "/", ""],
    ["实习目标2", "", "/", ""],
    ["实习目标3", "/", "", ""],
    ["实习目标4", "/", "", ""],
    ["合计", "", "", ""],
]
for r, row in enumerate(t2_data, start=2):
    for c, val in enumerate(row):
        align = WD_ALIGN_PARAGRAPH.LEFT if c == 0 else WD_ALIGN_PARAGRAPH.CENTER
        set_cell(t2.cell(r, c), val, size=10.5, bold=(r == 6), align=align)

add_para(doc, "", size=12)

# ============ 指导老师评语 ============
t3 = doc.add_table(rows=2, cols=3)
t3.style = "Table Grid"
t3.cell(0, 0).merge(t3.cell(0, 2))
set_cell(t3.cell(0, 0), "指导老师评语：", size=10.5, align=WD_ALIGN_PARAGRAPH.LEFT)
set_cell(t3.cell(1, 0), "实习成绩建议等级：", size=10.5, align=WD_ALIGN_PARAGRAPH.LEFT)
set_cell(t3.cell(1, 1), "指导教师签名：", size=10.5, align=WD_ALIGN_PARAGRAPH.LEFT)
set_cell(t3.cell(1, 2), "日期：", size=10.5, align=WD_ALIGN_PARAGRAPH.LEFT)

doc.add_page_break()

# ============ 正文 ============
add_heading(doc, "第一部分    实习总体目标", size=15)
for para in CONTENT_OVERALL.split("\n"):
    add_para(doc, para, indent_chars=2, size=12)

add_heading(doc, "第二部分   计算机工程技术", size=15)
add_para(doc, "背景技术", cn="黑体", size=12, bold=True, space_before=6, space_after=4)
for para in CONTENT_BG.split("\n"):
    add_para(doc, para, indent_chars=2, size=12)
add_para(doc, "应用前景", cn="黑体", size=12, bold=True, space_before=6, space_after=4)
for para in CONTENT_PROSPECT.split("\n"):
    add_para(doc, para, indent_chars=2, size=12)

add_heading(doc, "第三部分 计算机工程内容", size=15)
add_para(doc, "一、计划", cn="黑体", size=12, bold=True, space_before=6, space_after=4)
for para in CONTENT_PLAN.split("\n"):
    add_para(doc, para, indent_chars=2, size=12)
add_para(doc, "二、过程", cn="黑体", size=12, bold=True, space_before=6, space_after=4)
for para in CONTENT_PROCESS.split("\n"):
    add_para(doc, para, indent_chars=2, size=12)

add_heading(doc, "第四部分  实习小结", size=15)
for para in CONTENT_SUMMARY.split("\n"):
    add_para(doc, para, indent_chars=2, size=12)

add_heading(doc, "第五部分  参考文献", size=15)
for ref in REFS:
    add_para(doc, ref, size=10.5, indent_chars=0, space_after=3, sup_cites=False)

out = r"D:\Desktop\project\计算机工程实习报告-李文杰-终版.docx"
doc.save(out)
print("DONE ->", out)
