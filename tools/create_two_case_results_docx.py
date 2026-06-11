from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor


OUTPUT_DIR = Path(r"E:\agent\outputs\paper_results_section")
OUTPUT_PATH = OUTPUT_DIR / "两个复杂算例验证结果整理_论文结果部分.docx"


def set_cell_shading(cell, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


def set_cell_text(cell, text: str, bold: bool = False) -> None:
    cell.text = ""
    p = cell.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run(str(text))
    run.bold = bold
    run.font.name = "宋体"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    run.font.size = Pt(10)
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER


def add_table(doc: Document, headers: list[str], rows: list[list[str]]) -> None:
    table = doc.add_table(rows=1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.style = "Table Grid"
    hdr = table.rows[0].cells
    for i, header in enumerate(headers):
        set_cell_text(hdr[i], header, bold=True)
        set_cell_shading(hdr[i], "D9EAF7")
    for row in rows:
        cells = table.add_row().cells
        for i, value in enumerate(row):
            set_cell_text(cells[i], value)
    doc.add_paragraph()


def add_bullet(doc: Document, text: str) -> None:
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.space_after = Pt(2)
    run = p.add_run(text)
    run.font.name = "宋体"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    run.font.size = Pt(10.5)


def add_para(doc: Document, text: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.first_line_indent = Pt(21)
    p.paragraph_format.line_spacing = 1.25
    p.paragraph_format.space_after = Pt(6)
    run = p.add_run(text)
    run.font.name = "宋体"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    run.font.size = Pt(10.5)


def add_heading(doc: Document, text: str, level: int) -> None:
    p = doc.add_heading(text, level=level)
    for run in p.runs:
        run.font.name = "黑体"
        run._element.rPr.rFonts.set(qn("w:eastAsia"), "黑体")
        run.font.color.rgb = RGBColor(0, 0, 0)


def configure_document(doc: Document) -> None:
    section = doc.sections[0]
    section.top_margin = Cm(2.5)
    section.bottom_margin = Cm(2.5)
    section.left_margin = Cm(2.7)
    section.right_margin = Cm(2.7)

    styles = doc.styles
    styles["Normal"].font.name = "宋体"
    styles["Normal"]._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    styles["Normal"].font.size = Pt(10.5)

    for style_name in ["Heading 1", "Heading 2", "Heading 3"]:
        style = styles[style_name]
        style.font.name = "黑体"
        style._element.rPr.rFonts.set(qn("w:eastAsia"), "黑体")
        style.font.color.rgb = RGBColor(0, 0, 0)


def build_doc() -> Document:
    doc = Document()
    configure_document(doc)

    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = title.add_run("两个复杂算例验证结果整理（论文结果部分）")
    run.bold = True
    run.font.name = "黑体"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "黑体")
    run.font.size = Pt(16)

    subtitle = doc.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = subtitle.add_run("输入识别与交互补全验证 + 计算可靠性验证")
    run.font.name = "宋体"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    run.font.size = Pt(11)

    add_heading(doc, "1 验证思路", 1)
    add_para(
        doc,
        "论文结果部分可按两层验证组织。第一层验证前处理模块，即自然语言输入识别和缺失信息交互补全能力；"
        "第二层验证补全后的完整结构化模型进入有限元计算后的可靠性。两个复杂算例分别覆盖不同类型的信息缺失和不同有限元模型类型。"
    )
    add_para(
        doc,
        "Case 4 为复杂二维桁架，重点检验几何生成、斜杆拓扑和荷载作用范围；Case 11 为复杂二维刚架，重点检验刚架自由度、梁柱截面分组和楼层荷载规则。"
    )

    add_heading(doc, "2 算例设置", 1)
    add_table(
        doc,
        ["算例", "结构类型", "模型规模", "主要验证重点"],
        [
            ["Case 4", "复杂二维桁架", "55 节点，124 杆件", "几何生成、斜杆拓扑、荷载作用范围"],
            ["Case 11", "复杂二维刚架", "45 节点，72 构件", "刚架自由度、梁柱截面分组、楼层荷载规则"],
        ],
    )

    add_heading(doc, "2.1 Case 4 复杂桁架", 2)
    add_para(
        doc,
        "Case 4 为 10 跨 4 层二维复杂桁架。每跨水平间距为 4.0 m，每层层高为 3.0 m；"
        "4 层表示 4 个竖向区间，因此共有 5 排节点，每排 11 个节点，总节点数为 55。节点按层从左到右编号。"
    )
    add_para(
        doc,
        "所有相邻水平节点和相邻竖向节点均设置杆件。斜腹杆采用单斜杆规则而非 X 形双斜杆：第 2、3 层向上一层的每个单元格均设置一根斜杆，"
        "第 0、1 层只在偶数跨设置一根斜杆。斜杆方向按 col+level 奇偶性确定。总杆件数为 124。"
    )
    add_para(
        doc,
        "边界条件为节点 1 铰支，约束 ux 和 uy；节点 11 竖向滚支，仅约束 uy。顶层内部节点 46-54 受荷，"
        "节点 46-49 的 Fx=5000 N，节点 50-54 的 Fx=8000 N，节点 46-54 的 Fy 均为 -35000 N。"
        "材料弹性模量 E=2.06e11 Pa，所有杆件截面面积 A=4.0e-3 m2。"
    )

    add_heading(doc, "2.2 Case 11 复杂刚架", 2)
    add_para(
        doc,
        "Case 11 为 8 层 4 跨二维平面刚架。跨长为 6.0 m，层高为 3.6 m。节点按 story*5+bay+1 编号，"
        "其中 story=0..8，bay=0..4，共 45 个节点。柱连接相邻楼层同一轴线节点，共 40 根；梁连接 story=1..8 的相邻轴线节点，共 32 根。"
    )
    add_para(
        doc,
        "底层节点 1-5 为二维刚架固结支座，同时约束 ux、uy 和 theta。材料弹性模量 E=3.0e10 Pa。"
        "截面分为三组：1-4 层柱采用 lower_columns，A=0.30 m2、I=8.0e-3 m4；"
        "5-8 层柱采用 upper_columns，A=0.24 m2、I=5.5e-3 m4；所有梁采用 beams，A=0.20 m2、I=4.0e-3 m4。"
    )
    add_para(
        doc,
        "荷载作用于 story=1..8 的所有楼层节点，底层不加载。第 s 层所有节点水平荷载 Fx=2000*s N，方向为 +x；"
        "每层 bay=0 和 bay=4 的边轴节点 Fy=-70000 N，bay=1、2、3 的中间轴节点 Fy=-90000 N。"
    )

    add_heading(doc, "3 输入识别与交互补全验证结果", 1)
    add_para(
        doc,
        "每个算例均设置一个完整输入和三个缺失输入。完整输入用于检验信息充分时框架能否直接生成结构化 JSON；"
        "缺失输入用于检验框架能否发现有限元建模所需信息不足，并通过澄清交互补全模型。运行原则为：完整输入应直接通过，"
        "缺失输入首轮必须触发澄清，二轮补充必须依据框架本次实际返回的问题组织，标准答案仅用于最终验收。"
    )
    add_table(
        doc,
        ["算例", "输入样本", "首轮结果", "补充后结果"],
        [
            ["Case 4", "完整输入", "直接识别通过", "不需要澄清"],
            ["Case 4", "缺几何生成规则", "触发澄清", "补全后通过"],
            ["Case 4", "缺斜杆拓扑规则", "触发澄清", "补全后通过"],
            ["Case 4", "缺荷载作用范围", "触发澄清", "补全后通过"],
            ["Case 11", "完整输入", "直接识别通过", "不需要澄清"],
            ["Case 11", "缺支座自由度", "触发澄清", "补全后通过"],
            ["Case 11", "缺截面分组关系", "触发澄清", "补全后通过"],
            ["Case 11", "缺楼层荷载公式", "触发澄清", "补全后通过"],
        ],
    )
    add_para(
        doc,
        "结果表明，两个完整输入均未触发澄清并直接通过结构化验收；六个缺失输入均在首轮触发澄清，"
        "补充后均生成与标准模型一致的结构化 JSON。Case 4 最终 JSON 均包含 55 个节点、124 根杆件、2 个支座和 9 个荷载；"
        "Case 11 最终 JSON 均包含 45 个节点、72 根构件、5 个支座和 40 个荷载。"
    )

    add_heading(doc, "4 补全模型的有限元计算自洽性", 1)
    add_para(
        doc,
        "在补全后的完整结构化模型基础上，框架进一步执行二维有限元计算。计算过程不依赖 Abaqus，而是由框架根据节点、构件、材料、截面、支座和荷载信息独立组装整体刚度矩阵并求解。"
    )
    add_table(
        doc,
        ["算例", "方程残差 ||Kff uf-Ff||inf", "能量相对误差", "整体平衡最大残差", "判定"],
        [
            ["Case 4", "1.86e-09", "4.61e-15", "2.24e-08", "通过"],
            ["Case 11", "1.49e-08", "3.03e-14", "2.01e-08", "通过"],
        ],
    )
    add_para(
        doc,
        "两个算例的约束后方程残差、能量一致性误差和整体平衡残差均保持在较小量级，说明框架生成的有限元方程和后处理结果具有自洽性。"
    )

    add_heading(doc, "5 与 Abaqus 独立结果对比", 1)
    add_table(
        doc,
        ["算例", "对比指标", "误差结果"],
        [
            ["Case 4", "节点位移最大绝对误差", "4.99e-10"],
            ["Case 4", "支座反力最大绝对误差", "4.48e-09"],
            ["Case 4", "杆件轴力最大绝对误差", "0.243 N"],
            ["Case 11", "U1 最大相对误差", "1.6835%"],
            ["Case 11", "U2 最大相对误差", "0.2272%"],
            ["Case 11", "主受力构件轴力最大相对误差", "0.3363%"],
        ],
    )
    add_para(
        doc,
        "Case 4 的位移和支座反力与 Abaqus 结果几乎一致，杆件轴力最大绝对误差为 0.243 N。"
        "需要注意的是，部分桁架杆件轴力接近零，因此全体轴力最大相对误差会被小分母放大，论文中更适合报告轴力绝对误差。"
    )
    add_para(
        doc,
        "Case 11 的刚架结果中，U1 最大相对误差为 1.6835%，U2 最大相对误差为 0.2272%，主受力构件轴力最大相对误差为 0.3363%。"
        "说明框架计算结果与 Abaqus 独立计算结果在主要位移和主受力构件内力上具有较好一致性。"
    )
    add_para(
        doc,
        "对刚架弯矩，Abaqus 原始 SM 输出与框架端弯矩定义存在口径差异，因此不将原始 SM 作为主要可靠性指标。"
        "本文主要采用节点位移、支座反力和主受力构件轴力作为独立软件对比指标；若需比较端弯矩，应基于 Abaqus 的 U1/U2/UR3 位移结果按相同梁单元刚度关系反算。"
    )

    add_heading(doc, "6 可直接用于论文的结果表述", 1)
    add_para(
        doc,
        "本文选取复杂桁架和复杂刚架两个算例对框架进行验证。复杂桁架算例重点考察几何规则、斜杆拓扑和荷载作用范围的识别与补全；"
        "复杂刚架算例重点考察转角自由度、梁柱截面分组和楼层荷载规则的识别与补全。"
    )
    add_para(
        doc,
        "结果显示，两个完整输入均可直接生成完整结构化模型；六个缺失输入均能在首轮触发澄清，并在用户补充后得到与标准答案一致的 JSON 模型。"
        "这说明前处理模块不仅能够处理完整自然语言输入，也能够对有限元建模中的关键缺失信息进行交互式补全。"
    )
    add_para(
        doc,
        "在计算可靠性方面，两个补全模型均通过刚度矩阵自洽性、方程残差、能量一致性和整体平衡检查。"
        "进一步与 Abaqus 独立计算结果对比表明，复杂桁架的位移和反力误差接近数值精度水平，复杂刚架的 U1、U2 和主轴力误差均处于较小范围。"
        "因此，该框架在输入识别、交互补全和后续有限元计算三个层面均表现出较好的可行性和可靠性。"
    )

    add_heading(doc, "7 数据文件位置", 1)
    add_bullet(doc, r"输入识别运行日志：E:\agent\experiments\input_recognition\interactive_missing_info\run_packages\run_20260519_130045\logs\complete_and_missing_full_detection_20260519_130045.json")
    add_bullet(doc, r"方程与平衡检查摘要：E:\agent\experiments\calculation_reliability\complete_model_validation\equation_and_equilibrium_summary.json")
    add_bullet(doc, r"Abaqus 对比摘要：E:\agent\experiments\calculation_reliability\complete_model_validation\abaqus_comparison_summary.md")
    add_bullet(doc, r"刚架对比表：E:\agent\experiments\calculation_reliability\complete_model_validation\case11_complex_frame\frame_framework_vs_abaqus_table_fixed.md")
    add_bullet(doc, r"刚架弯矩口径诊断：E:\agent\experiments\calculation_reliability\complete_model_validation\case11_complex_frame\frame_moment_diagnostic.md")

    return doc


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    doc = build_doc()
    doc.save(OUTPUT_PATH)
    print(OUTPUT_PATH)


if __name__ == "__main__":
    main()
