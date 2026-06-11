from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor


OUTPUT_DIR = Path(r"E:\agent\outputs\paper_results_section")
OUTPUT_PATH = OUTPUT_DIR / "两个复杂算例验证结果整理_论文结果部分_详细版.docx"


def set_run_font(run, font_name: str = "宋体", size: float = 10.5, bold: bool = False) -> None:
    run.font.name = font_name
    run._element.rPr.rFonts.set(qn("w:eastAsia"), font_name)
    run.font.size = Pt(size)
    run.bold = bold


def shade_cell(cell, fill: str = "D9EAF7") -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


def cell_text(cell, text: str, bold: bool = False, align_center: bool = True, size: float = 9.5) -> None:
    cell.text = ""
    p = cell.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER if align_center else WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_after = Pt(0)
    run = p.add_run(str(text))
    set_run_font(run, size=size, bold=bold)
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER


def add_table(doc: Document, headers: list[str], rows: list[list[str]], font_size: float = 9.5) -> None:
    table = doc.add_table(rows=1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.style = "Table Grid"
    for i, header in enumerate(headers):
        cell_text(table.rows[0].cells[i], header, bold=True, size=font_size)
        shade_cell(table.rows[0].cells[i])
    for row in rows:
        cells = table.add_row().cells
        for i, value in enumerate(row):
            cell_text(cells[i], value, align_center=False if len(str(value)) > 18 else True, size=font_size)
    doc.add_paragraph()


def add_para(doc: Document, text: str, first_line: bool = True) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.line_spacing = 1.25
    p.paragraph_format.space_after = Pt(5)
    if first_line:
        p.paragraph_format.first_line_indent = Pt(21)
    run = p.add_run(text)
    set_run_font(run)


def add_bullet(doc: Document, text: str) -> None:
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.space_after = Pt(2)
    run = p.add_run(text)
    set_run_font(run, size=10)


def add_heading(doc: Document, text: str, level: int) -> None:
    p = doc.add_heading(text, level=level)
    for run in p.runs:
        set_run_font(run, "黑体", 14 if level == 1 else 12, True)
        run.font.color.rgb = RGBColor(0, 0, 0)


def configure(doc: Document) -> None:
    section = doc.sections[0]
    section.top_margin = Cm(2.4)
    section.bottom_margin = Cm(2.4)
    section.left_margin = Cm(2.6)
    section.right_margin = Cm(2.6)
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
    configure(doc)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("复杂桁架与复杂刚架算例验证结果整理")
    set_run_font(r, "黑体", 16, True)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("论文结果部分详细稿")
    set_run_font(r, "宋体", 11)

    add_heading(doc, "1 验证目标与总体设计", 1)
    add_para(
        doc,
        "为验证所提出框架在有限元分析任务中的可行性，本文选取复杂桁架和复杂刚架两个算例进行结果分析。"
        "验证并不只考察最终计算数值，而是分为两个层次：第一层验证自然语言输入识别和缺失信息交互补全能力；"
        "第二层验证补全后的结构化模型进入有限元计算后的可靠性。"
    )
    add_para(
        doc,
        "第一层验证关注前处理模块是否能够把用户输入转化为完整、可计算的 JSON 模型。当输入信息完整时，框架应直接完成结构化识别；"
        "当输入故意缺失关键有限元建模信息时，框架应主动触发澄清，并在用户根据实际反馈补充后生成与标准模型一致的结构化 JSON。"
    )
    add_para(
        doc,
        "第二层验证关注计算结果的可信性。补全后的模型先由框架独立组装有限元方程并求解，再通过模型一致性、有限元方程自洽性、整体平衡残差和 Abaqus 独立数值结果对比共同说明计算可靠性。"
    )

    add_table(
        doc,
        ["验证层次", "验证对象", "核心问题", "主要判据"],
        [
            ["第一层", "输入识别与交互补全", "自然语言是否能转化为完整有限元模型", "完整输入直接通过；缺失输入触发澄清；补全 JSON 与标准答案一致"],
            ["第二层", "补全模型计算可靠性", "补全模型是否能得到可信有限元结果", "方程残差、能量一致性、整体平衡残差和 Abaqus 数值对比均满足要求"],
        ],
        9,
    )

    add_heading(doc, "2 算例定义", 1)
    add_para(
        doc,
        "两个算例分别命名为复杂桁架和复杂刚架。复杂桁架用于考察几何生成、杆件拓扑和荷载作用范围等桁架类问题；"
        "复杂刚架用于考察转角自由度、梁柱截面分组和楼层荷载规则等刚架类问题。两者的缺失信息类型刻意区分，以避免重复验证同一种缺失模式。"
    )
    add_table(
        doc,
        ["算例名称", "结构类型", "模型规模", "主要验证内容"],
        [
            ["复杂桁架", "二维平面桁架", "55 节点，124 杆件", "几何生成规则、斜腹杆拓扑、荷载作用范围"],
            ["复杂刚架", "二维平面刚架", "45 节点，72 构件", "固结自由度、梁柱截面分组、楼层荷载展开规则"],
        ],
    )

    add_heading(doc, "2.1 复杂桁架算例", 2)
    add_para(
        doc,
        "复杂桁架为 10 跨 4 层二维桁架。这里 4 层指 4 个竖向区间，因此共有 5 排节点，每排 11 个节点，总节点数为 55。"
        "每跨水平间距为 4.0 m，每层层高为 3.0 m，节点按层从左到右编号。"
    )
    add_para(
        doc,
        "构件方面，所有相邻水平节点和相邻竖向节点均设置杆件。斜腹杆采用单斜杆而非 X 形双斜杆：第 2、3 层向上一层的每个单元格均设置一根斜杆；"
        "第 0、1 层只在 col=0,2,4,6,8 的跨内设置一根斜杆。斜杆方向按 col+level 的奇偶性确定：偶数时连接左下节点到右上节点，奇数时连接右下节点到左上节点。"
    )
    add_para(
        doc,
        "支座和荷载方面，节点 1 为铰支，约束 ux 和 uy；节点 11 为竖向滚支，仅约束 uy。顶层荷载仅作用于内部节点 46-54，不包括端部节点 45 和 55；"
        "节点 46-49 的 Fx=5000 N，节点 50-54 的 Fx=8000 N，节点 46-54 的 Fy 均为 -35000 N。材料弹性模量 E=2.06e11 Pa，所有杆件截面面积 A=4.0e-3 m2。"
    )
    add_table(
        doc,
        ["项目", "复杂桁架参数"],
        [
            ["几何", "10 跨、4 个竖向区间；跨长 4.0 m；层高 3.0 m；55 节点"],
            ["构件", "水平相邻全连、竖向相邻全连、按规则布置单斜腹杆；共 124 杆件"],
            ["支座", "节点 1 铰支；节点 11 竖向滚支"],
            ["荷载", "顶层内部节点 46-54 受荷；Fx 分段取 5000 N 和 8000 N；Fy=-35000 N"],
            ["材料截面", "E=2.06e11 Pa；A=4.0e-3 m2"],
        ],
    )

    add_heading(doc, "2.2 复杂刚架算例", 2)
    add_para(
        doc,
        "复杂刚架为 8 层 4 跨二维平面刚架，跨长 6.0 m，层高 3.6 m。节点按 story*5+bay+1 编号，其中 story=0..8，bay=0..4，共 45 个节点。"
        "柱连接相邻楼层同一轴线节点，共 40 根；梁布置于 story=1..8 的楼层高度，每层连接相邻轴线节点，共 32 根。"
    )
    add_para(
        doc,
        "底层节点 1-5 均为二维刚架固结支座，同时约束 ux、uy 和 theta。材料弹性模量 E=3.0e10 Pa。"
        "截面分为三组：1-4 层柱采用 lower_columns，A=0.30 m2、I=8.0e-3 m4；5-8 层柱采用 upper_columns，A=0.24 m2、I=5.5e-3 m4；所有梁采用 beams，A=0.20 m2、I=4.0e-3 m4。"
    )
    add_para(
        doc,
        "荷载作用于 story=1..8 的所有楼层节点，底层 story=0 不加载。第 s 层所有节点水平荷载 Fx=2000*s N，方向为 +x；"
        "每层 bay=0 和 bay=4 的边轴节点 Fy=-70000 N，bay=1、2、3 的中间轴节点 Fy=-90000 N。"
    )
    add_table(
        doc,
        ["项目", "复杂刚架参数"],
        [
            ["几何", "8 层、4 跨；跨长 6.0 m；层高 3.6 m；45 节点"],
            ["构件", "40 根柱、32 根梁；梁柱均按刚接处理"],
            ["支座", "底层节点 1-5 固结，约束 ux、uy、theta"],
            ["截面", "1-4 层柱、5-8 层柱、梁三组截面分别定义 A 和 I"],
            ["荷载", "story=1..8 楼层节点加载；Fx=2000*s N；边轴和中间轴 Fy 不同"],
        ],
    )

    add_heading(doc, "3 第一层验证：输入识别与交互补全", 1)
    add_heading(doc, "3.1 评判标准", 2)
    add_para(
        doc,
        "第一层验证只评价输入识别与交互补全能力，不评价有限元求解结果。评判对象包括首轮输入的缺失项识别、澄清反馈质量、二轮补充后的 JSON 完整性以及与标准答案的一致性。"
    )
    add_bullet(doc, "完整输入样本应直接通过解析，不应触发澄清；最终结构化 JSON 应与标准答案一致。")
    add_bullet(doc, "缺失输入样本首轮必须触发澄清，不能直接进入完整 JSON 验收。")
    add_bullet(doc, "澄清问题必须命中设计缺失项，不允许泛泛要求补充信息，也不允许编造默认值。")
    add_bullet(doc, "二轮补充必须根据本次实际 clarification_questions 组织，标准答案只用于最终验收。")
    add_bullet(doc, "最终 JSON 必须包含 structure_type、nodes、构件、supports、loads、materials 和 sections。")
    add_bullet(doc, "坐标、荷载、材料和截面参数统一采用 SI 单位；构件方向不作为错误，即 1-2 与 2-1 等价。")
    add_para(
        doc,
        "失败判据包括：首轮未触发澄清、澄清问题未命中关键缺失字段、框架自动假设缺失参数、实验者使用预设答案补充、二轮补充后 JSON 仍不完整，或最终节点、构件、支座、荷载、材料、截面与标准答案不一致。"
    )

    add_heading(doc, "3.2 实验运行原则", 2)
    add_para(
        doc,
        "本实验强调真实交互而非预设答案回填。每个缺失样本先提交首轮输入并记录框架实际返回的澄清内容；随后实验者只能根据这些实际问题组织补充内容。"
        "如果框架没有问到某个关键缺失项，实验者不得主动补入该项标准答案，而应记录为反馈未命中。"
    )
    add_table(
        doc,
        ["步骤", "操作", "记录内容"],
        [
            ["1", "提交首轮输入", "initial_input、model_draft、completeness_diagnostic"],
            ["2", "记录框架反馈", "clarification_needed、clarification_message、clarification_questions"],
            ["3", "组织二轮补充", "actual_supplement_input、supplement_basis"],
            ["4", "再次解析", "最终 parsed_problem JSON"],
            ["5", "最终验收", "节点、构件、支座、荷载、材料和截面与标准答案一致性"],
        ],
    )

    add_heading(doc, "3.3 复杂桁架输入缺失验证过程", 2)
    add_para(
        doc,
        "复杂桁架设置一个完整输入和三个缺失输入。三个缺失输入分别针对几何生成规则、斜腹杆拓扑和荷载作用范围，覆盖从低到高不同程度的信息缺失。"
    )
    add_table(
        doc,
        ["样本", "缺失内容", "首轮澄清命中点", "二轮补充依据", "验收结果"],
        [
            ["完整输入", "无", "未触发澄清，直接识别", "不需要补充", "55 节点、124 杆件、2 支座、9 荷载，通过"],
            ["缺几何规则", "跨长、层高、编号规则", "询问跨长、层高、节点编号，并同时发现斜杆和荷载范围仍需确认", "补充 4.0 m 跨长、3.0 m 层高、逐层编号、斜杆规则和顶层 46-54 荷载", "补全后 JSON 与标准答案一致"],
            ["缺斜杆拓扑", "斜杆类型、层跨范围、方向规则", "指出“设置斜腹杆”不足以确定拓扑，询问单斜或 X 形、布置层和端部跨", "补充单斜杆、第 2/3 层全跨、第 0/1 层偶数跨、按 col+level 奇偶定向", "补全后生成 124 杆件，拓扑一致"],
            ["缺荷载范围", "受载节点范围、端部节点、Fx/Fy 数值", "询问顶层是否全部加载、是否包含端部节点、Fx/Fy 数值和单位，同时确认斜杆方向", "补充 46-54 加载、45/55 不加载、Fx 分段、Fy=-35000 N", "补全后生成 9 个荷载，数值一致"],
        ],
        8.5,
    )

    add_heading(doc, "3.4 复杂刚架输入缺失验证过程", 2)
    add_para(
        doc,
        "复杂刚架设置一个完整输入和三个缺失输入。三个缺失输入分别针对二维刚架固结自由度、梁柱截面分组和楼层荷载展开规则，与复杂桁架形成互补。"
    )
    add_table(
        doc,
        ["样本", "缺失内容", "首轮澄清命中点", "二轮补充依据", "验收结果"],
        [
            ["完整输入", "无", "未触发澄清，直接识别", "不需要补充", "45 节点、72 构件、5 支座、40 荷载，通过"],
            ["缺支座自由度", "底层固结是否约束 theta", "询问底层 1-5 柱脚是否完全固结，即 ux、uy、theta 均约束", "补充底层 1-5 节点均约束 ux、uy、theta，并确认无斜撑", "补全后 5 个支座均为刚架固结"],
            ["缺截面分组", "三组 A/I 与构件类别对应关系", "询问三组截面分别用于哪些构件，并确认边轴/中间轴荷载定义和 s 的含义", "补充下部柱、上部柱、梁三组截面对应关系，并确认楼层荷载规则", "补全后截面分组与构件分配一致"],
            ["缺楼层荷载公式", "倒三角水平荷载公式、竖向荷载数值、加载楼层", "询问水平荷载最大值/方向/作用节点、竖向节点荷载、梁楼层、节点编号和底层柱建模", "补充 Fx=2000*s N，story=1..8 全节点，边轴/中间轴 Fy，梁层和柱建模规则", "补全后生成 40 个荷载，规则一致"],
        ],
        8.5,
    )

    add_heading(doc, "3.5 第一层验证结果汇总", 2)
    add_para(
        doc,
        "运行结果显示，复杂桁架和复杂刚架的完整输入均未触发澄清并直接通过结构化验收；六个缺失输入均在首轮触发澄清，二轮补充后均通过最终 JSON 验收。"
        "其中，复杂桁架最终 JSON 均包含 55 个节点、124 根杆件、2 个支座和 9 个荷载；复杂刚架最终 JSON 均包含 45 个节点、72 根构件、5 个支座和 40 个荷载。"
    )
    add_table(
        doc,
        ["算例", "完整输入", "缺失输入数量", "首轮澄清结果", "二轮补全结果"],
        [
            ["复杂桁架", "直接通过", "3", "3/3 触发澄清", "3/3 通过 JSON 一致性验收"],
            ["复杂刚架", "直接通过", "3", "3/3 触发澄清", "3/3 通过 JSON 一致性验收"],
        ],
    )

    add_heading(doc, "4 第二层验证：补全模型计算可靠性", 1)
    add_heading(doc, "4.1 评判标准", 2)
    add_para(
        doc,
        "第二层验证在第一层补全后的完整模型上进行，不直接使用标准答案作为计算输入。标准答案只用于检查补全模型的一致性，框架计算结果由补全后的 parsed_problem 独立生成。"
    )
    add_bullet(doc, "模型一致性：检查补全模型与标准模型在节点数、坐标、构件拓扑、支座、荷载、材料和截面上的一致性。")
    add_bullet(doc, "有限元方程自洽性：检查总体刚度矩阵对称性、约束后刚度矩阵秩、条件数、Kff uf-Ff 方程残差和能量一致性。")
    add_bullet(doc, "整体平衡残差：统计整体水平力、竖向力和力矩平衡残差，确认支座反力与外荷载平衡。")
    add_bullet(doc, "Abaqus 独立对比：桁架对比节点位移、支座反力和杆件轴力；刚架对比节点位移、支座反力和主受力构件轴力。")
    add_para(
        doc,
        "对复杂刚架，Abaqus 原始 SM 输出与框架端弯矩定义存在口径差异，因此原始 SM 不作为主要可靠性指标。若需严格比较端弯矩，应基于 Abaqus 的 U1/U2/UR3 位移结果按相同梁单元刚度关系反算。"
    )

    add_heading(doc, "4.2 框架有限元计算自洽性结果", 2)
    add_table(
        doc,
        ["算例", "节点位移数", "单元结果数", "方程残差", "条件数"],
        [
            ["复杂桁架", "55", "124", "1.86e-09", "1997.60"],
            ["复杂刚架", "45", "72", "1.49e-08", "20201.95"],
        ],
    )
    add_table(
        doc,
        ["算例", "方程检查", "平衡检查", "能量相对误差", "整体平衡最大残差"],
        [
            ["复杂桁架", "通过", "通过", "4.61e-15", "2.24e-08"],
            ["复杂刚架", "通过", "通过", "3.03e-14", "2.01e-08"],
        ],
    )
    add_para(
        doc,
        "两个算例的方程残差、能量相对误差和整体平衡最大残差均处于较小量级，表明补全模型经框架有限元计算后能够满足基本力学自洽性要求。"
    )

    add_heading(doc, "4.3 与 Abaqus 独立结果对比", 2)
    add_table(
        doc,
        ["算例", "对比对象", "误差指标", "结果"],
        [
            ["复杂桁架", "节点位移", "最大绝对误差", "4.99e-10"],
            ["复杂桁架", "支座反力", "最大绝对误差", "4.48e-09"],
            ["复杂桁架", "杆件轴力", "最大绝对误差", "0.243 N"],
            ["复杂刚架", "U1 位移", "最大相对误差", "1.6835%"],
            ["复杂刚架", "U2 位移", "最大相对误差", "0.2272%"],
            ["复杂刚架", "主受力构件轴力", "最大相对误差", "0.3363%"],
        ],
    )
    add_para(
        doc,
        "复杂桁架的位移和支座反力与 Abaqus 结果几乎一致，杆件轴力最大绝对误差为 0.243 N。由于部分桁架杆件轴力接近零，"
        "全体杆件轴力最大相对误差会受到小分母影响，因此论文中更适合报告轴力绝对误差并结合位移、反力结果说明一致性。"
    )
    add_para(
        doc,
        "复杂刚架的 U1 位移最大相对误差为 1.6835%，U2 位移最大相对误差为 0.2272%，主受力构件轴力最大相对误差为 0.3363%。"
        "这些指标表明框架计算结果与 Abaqus 独立计算结果在主要位移响应和主受力构件内力上具有较好一致性。"
    )

    add_heading(doc, "5 可直接写入论文的结果表述", 1)
    add_para(
        doc,
        "本文选取复杂桁架和复杂刚架两个算例对框架进行验证。复杂桁架算例重点考察几何生成规则、斜腹杆拓扑和荷载作用范围的识别与补全；"
        "复杂刚架算例重点考察转角自由度、梁柱截面分组和楼层荷载规则的识别与补全。两个算例分别覆盖桁架和刚架两类杆系结构，并包含不同类型、不同程度的输入信息缺失。"
    )
    add_para(
        doc,
        "在输入识别验证中，每个算例均设置一个完整输入和三个缺失输入。结果显示，两个完整输入均可直接生成完整结构化模型；六个缺失输入均能在首轮触发澄清，"
        "并在用户根据实际澄清问题补充后得到与标准答案一致的 JSON 模型。该结果说明框架不仅能处理完整自然语言输入，也能对有限元建模中的关键缺失信息进行交互式补全。"
    )
    add_para(
        doc,
        "在计算可靠性验证中，补全后的复杂桁架和复杂刚架模型均通过刚度矩阵自洽性、方程残差、能量一致性和整体平衡检查。"
        "进一步与 Abaqus 独立数值结果对比表明，复杂桁架的位移和反力误差接近数值精度水平，复杂刚架的 U1、U2 和主受力构件轴力误差均处于较小范围。"
        "因此，所提出框架在输入识别、交互补全和后续有限元计算三个层面均表现出较好的可行性和可靠性。"
    )

    add_heading(doc, "6 数据与脚本位置", 1)
    add_bullet(doc, r"输入识别运行日志：E:\agent\experiments\input_recognition\interactive_missing_info\run_packages\run_20260519_130045\logs\complete_and_missing_full_detection_20260519_130045.json")
    add_bullet(doc, r"交互评判标准：E:\agent\experiments\input_recognition\interactive_missing_info\evaluation_standard.md")
    add_bullet(doc, r"运行协议：E:\agent\experiments\input_recognition\interactive_missing_info\run_protocol.md")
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
