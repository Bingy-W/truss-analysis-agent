from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor


OUTPUT_DIR = Path(r"E:\agent\outputs\paper_key_result_tables")
OUTPUT_PATH = OUTPUT_DIR / "桁架与刚架关键结果对比表.docx"


def set_east_asia_font(run, font_name: str = "宋体", size: float | None = None) -> None:
    run.font.name = font_name
    run._element.rPr.rFonts.set(qn("w:eastAsia"), font_name)
    if size is not None:
        run.font.size = Pt(size)


def set_cell_shading(cell, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


def set_cell_text(cell, text: str, bold: bool = False, align=WD_ALIGN_PARAGRAPH.CENTER) -> None:
    cell.text = ""
    p = cell.paragraphs[0]
    p.alignment = align
    p.paragraph_format.space_after = Pt(0)
    run = p.add_run(str(text))
    run.bold = bold
    set_east_asia_font(run, "宋体", 8.5)
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER


def configure_document(doc: Document) -> None:
    section = doc.sections[0]
    section.orientation = WD_ORIENT.LANDSCAPE
    section.page_width = Cm(29.7)
    section.page_height = Cm(21.0)
    section.top_margin = Cm(2.0)
    section.bottom_margin = Cm(2.0)
    section.left_margin = Cm(1.8)
    section.right_margin = Cm(1.8)

    styles = doc.styles
    styles["Normal"].font.name = "宋体"
    styles["Normal"]._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    styles["Normal"].font.size = Pt(10.5)
    for style_name in ["Heading 1", "Heading 2"]:
        style = styles[style_name]
        style.font.name = "黑体"
        style._element.rPr.rFonts.set(qn("w:eastAsia"), "黑体")
        style.font.color.rgb = RGBColor(0, 0, 0)


def add_title(doc: Document, text: str) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run(text)
    run.bold = True
    set_east_asia_font(run, "黑体", 16)
    p.paragraph_format.space_after = Pt(12)


def add_heading(doc: Document, text: str, level: int = 1) -> None:
    p = doc.add_heading(text, level=level)
    for run in p.runs:
        set_east_asia_font(run, "黑体", 12 if level == 1 else 11)
        run.font.color.rgb = RGBColor(0, 0, 0)


def add_para(doc: Document, text: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.first_line_indent = Pt(21)
    p.paragraph_format.line_spacing = 1.25
    p.paragraph_format.space_after = Pt(6)
    run = p.add_run(text)
    set_east_asia_font(run, "宋体", 10.5)


def add_caption(doc: Document, text: str) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(3)
    p.paragraph_format.space_after = Pt(4)
    run = p.add_run(text)
    run.bold = True
    set_east_asia_font(run, "宋体", 10)


def add_table(doc: Document, headers: list[str], rows: list[list[str]], widths_cm: list[float]) -> None:
    table = doc.add_table(rows=1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.style = "Table Grid"
    table.autofit = False

    for i, width in enumerate(widths_cm):
        table.columns[i].width = Cm(width)

    header_cells = table.rows[0].cells
    for i, header in enumerate(headers):
        header_cells[i].width = Cm(widths_cm[i])
        set_cell_text(header_cells[i], header, bold=True)
        set_cell_shading(header_cells[i], "D9EAF7")

    for row in rows:
        cells = table.add_row().cells
        for i, value in enumerate(row):
            cells[i].width = Cm(widths_cm[i])
            align = WD_ALIGN_PARAGRAPH.LEFT if i == 1 else WD_ALIGN_PARAGRAPH.CENTER
            set_cell_text(cells[i], value, align=align)
    doc.add_paragraph()


def build_doc() -> Document:
    doc = Document()
    configure_document(doc)
    add_title(doc, "复杂桁架与复杂刚架关键计算结果对比")

    add_para(
        doc,
        "为验证本文框架有限元计算结果的可靠性，选取复杂桁架和复杂刚架两个补全后的完整模型进行计算，并将本框架结果与 Abaqus 独立计算结果进行对比。"
        "表中仅列出控制性响应指标，包括位移极值、应力或轴力极值等关键结果。"
    )

    add_heading(doc, "1 复杂桁架关键结果对比", 1)
    add_para(
        doc,
        "复杂桁架结果对比如表1所示。可以看出，本框架与 Abaqus 在最大水平位移、最大竖向位移、最大位移合量以及杆件最大拉压应力上均保持高度一致。"
        "其中最大水平位移出现在顶层左端节点，最大竖向位移和最大位移合量均出现在跨中顶层节点；最大压应力出现在右端下部竖杆，最大拉应力出现在右侧中部竖向杆件。"
        "这说明两种方法不仅极值数值吻合，而且控制节点和控制杆件位置一致。"
    )
    add_caption(doc, "表1 复杂桁架关键计算结果对比")
    add_table(
        doc,
        ["对比指标", "控制位置", "本框架结果", "Abaqus结果", "绝对误差", "相对误差"],
        [
            ["最大水平位移 Ux / mm", "节点45，坐标(0.0, 12.0)", "6.60476056", "6.60476042", "1.445e-7", "2.188e-8"],
            ["最大竖向位移 Uy / mm", "节点50，坐标(20.0, 12.0)", "-11.5365692", "-11.5365693", "1.669e-7", "1.447e-8"],
            ["最大位移合量 / mm", "节点50，坐标(20.0, 12.0)", "12.4047102", "12.4047104", "2.103e-7", "1.695e-8"],
            ["最大压应力 / MPa", "杆件61，节点11-22", "-43.8750000", "-43.8750007", "6.724e-7", "1.533e-8"],
            ["最大拉应力 / MPa", "杆件82，节点32-43", "36.2604106", "36.2604009", "9.704e-6", "2.676e-7"],
        ],
        [4.4, 6.2, 3.6, 3.6, 3.2, 3.2],
    )

    add_heading(doc, "2 复杂刚架关键结果对比", 1)
    add_para(
        doc,
        "复杂刚架结果对比如表2所示。刚架算例中，本框架与 Abaqus 在水平位移、竖向位移和主受力构件轴力上具有较好一致性。"
        "最大水平位移均位于顶层左端节点，最大竖向位移均位于顶层右端节点，最大轴力均出现在右侧底层柱。"
        "Abaqus 参考模型采用与本文二维刚架单元一致的 Euler-Bernoulli 梁柱口径，并按二维矩形截面方向输入截面尺寸。"
    )
    add_caption(doc, "表2 复杂刚架关键计算结果对比")
    add_table(
        doc,
        ["对比指标", "控制位置", "本框架结果", "Abaqus结果", "绝对误差", "相对误差"],
        [
            ["最大水平位移 Ux / mm", "节点41，坐标(0.0, 28.8)", "32.346823", "32.346822", "9.142e-7", "4.333e-8"],
            ["最大竖向位移 Uy / mm", "节点45，坐标(24.0, 28.8)", "-1.501101", "-1.501101", "4.894e-8", "5.047e-8"],
            ["最大转角 theta / rad", "节点11，坐标(0.0, 7.2)", "-1.346e-3", "-1.346e-3", "4.9e-11", "3.6e-8"],
            ["最大轴力 / kN", "构件5，节点5-10", "835.698", "835.698", "1.6e-4", "9.7e-7"],
        ],
        [4.4, 6.2, 3.6, 3.6, 3.2, 3.2],
    )
    add_para(
        doc,
        "综合两类算例可见，复杂桁架和复杂刚架的关键响应均与 Abaqus 独立结果保持高度一致。"
        "上述结果说明，补全后的结构化模型能够支持后续有限元计算，并且计算结果具有可复核性。"
    )
    return doc


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    doc = build_doc()
    doc.save(OUTPUT_PATH)
    print(OUTPUT_PATH)


if __name__ == "__main__":
    main()
