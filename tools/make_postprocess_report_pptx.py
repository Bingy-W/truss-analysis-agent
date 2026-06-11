# -*- coding: utf-8 -*-
"""Build an editable PPTX version of the post-processing report figure."""
from __future__ import annotations

from pathlib import Path

import fitz
from PIL import Image, ImageOps
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt


ROOT = Path("E:/agent")
ANALYSIS_DIR = ROOT / "outputs" / "analysis_20260109_235939"
PDF_PATH = ANALYSIS_DIR / "report.pdf"
FORCE_PATH = ANALYSIS_DIR / "images" / "force_diagram.png"
SOURCE_PNG = ROOT / "outputs" / "discussion-supplement" / "postprocess_report_excerpt_fixed.png"
OUT_DIR = ROOT / "outputs" / "discussion-supplement"
OUT_PATH = OUT_DIR / "postprocess_report_excerpt_editable.pptx"
SHARP_OUT_PATH = OUT_DIR / "postprocess_report_excerpt_editable_sharp.pptx"
ASSET_DIR = OUT_DIR / "postprocess_report_ppt_assets"


CANVAS_W, CANVAS_H = 2400, 1450
SLIDE_W_IN = 13.333
SLIDE_H_IN = SLIDE_W_IN * CANVAS_H / CANVAS_W


COLORS = {
    "bg": RGBColor(248, 251, 255),
    "blue": RGBColor(23, 83, 173),
    "green": RGBColor(18, 126, 83),
    "orange": RGBColor(230, 98, 35),
    "dark": RGBColor(24, 39, 66),
    "muted": RGBColor(95, 110, 135),
    "line": RGBColor(190, 205, 225),
    "light_blue": RGBColor(235, 243, 255),
    "light_green": RGBColor(235, 250, 244),
    "light_orange": RGBColor(255, 244, 237),
    "white": RGBColor(255, 255, 255),
    "red": RGBColor(165, 58, 58),
}


def px(value: float) -> int:
    return int(value)


def x(value: float):
    return Inches(value / CANVAS_W * SLIDE_W_IN)


def y(value: float):
    return Inches(value / CANVAS_H * SLIDE_H_IN)


def w(value: float):
    return Inches(value / CANVAS_W * SLIDE_W_IN)


def h(value: float):
    return Inches(value / CANVAS_H * SLIDE_H_IN)


def set_line(shape, color: RGBColor, width_pt: float = 1.2):
    shape.line.color.rgb = color
    shape.line.width = Pt(width_pt)


def set_fill(shape, color: RGBColor):
    shape.fill.solid()
    shape.fill.fore_color.rgb = color


def add_round_rect(slide, left, top, width, height, fill, line, radius_shape=MSO_SHAPE.ROUNDED_RECTANGLE, line_width=1.2):
    shape = slide.shapes.add_shape(radius_shape, x(left), y(top), w(width), h(height))
    set_fill(shape, fill)
    set_line(shape, line, line_width)
    return shape


def add_text(slide, left, top, width, height, text, size=18, color=None, bold=False, align=PP_ALIGN.LEFT):
    box = slide.shapes.add_textbox(x(left), y(top), w(width), h(height))
    tf = box.text_frame
    tf.clear()
    tf.margin_left = Inches(0.02)
    tf.margin_right = Inches(0.02)
    tf.margin_top = Inches(0.01)
    tf.margin_bottom = Inches(0.01)
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.text = text
    p.alignment = align
    for run in p.runs:
        run.font.name = "Microsoft YaHei"
        run.font.size = Pt(size)
        run.font.bold = bold
        run.font.color.rgb = color or COLORS["dark"]
    return box


def add_multiline_text(slide, left, top, width, height, lines, size=16, color=None, bold=False, align=PP_ALIGN.LEFT):
    box = slide.shapes.add_textbox(x(left), y(top), w(width), h(height))
    tf = box.text_frame
    tf.clear()
    tf.margin_left = Inches(0.04)
    tf.margin_right = Inches(0.04)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    for i, text in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = text
        p.alignment = align
        for run in p.runs:
            run.font.name = "Microsoft YaHei"
            run.font.size = Pt(size)
            run.font.bold = bold
            run.font.color.rgb = color or COLORS["dark"]
    return box


def add_arrow(slide, x1, y1, x2, y2, color, width_pt=2.0):
    line = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, x(x1), y(y1), x(x2), y(y2))
    line.line.color.rgb = color
    line.line.width = Pt(width_pt)
    line.line.end_arrowhead = True
    return line


def render_pdf_page(doc: fitz.Document, page_index: int, zoom=4.0) -> Image.Image:
    pixmap = doc[page_index].get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
    return Image.frombytes("RGB", [pixmap.width, pixmap.height], pixmap.samples)


def save_crop(content: Image.Image, out_path: Path, crop=None, max_size=(2200, 1360)):
    if crop:
        cw, ch = content.size
        x1, y1, x2, y2 = crop
        content = content.crop((px(cw * x1), px(ch * y1), px(cw * x2), px(ch * y2)))
    content = ImageOps.contain(content, max_size, method=Image.Resampling.LANCZOS)
    content.save(out_path)
    return out_path


def prepare_assets():
    ASSET_DIR.mkdir(parents=True, exist_ok=True)
    doc = fitz.open(str(PDF_PATH))
    assets = {
        "member_table": save_crop(render_pdf_page(doc, 4), ASSET_DIR / "member_table.png", crop=(0.18, 0.42, 0.82, 0.90)),
        "reaction_disp": save_crop(render_pdf_page(doc, 5), ASSET_DIR / "reaction_displacement.png", crop=(0.08, 0.10, 0.92, 0.66)),
        "force_diagram": save_crop(Image.open(FORCE_PATH).convert("RGB"), ASSET_DIR / "force_diagram.png", max_size=(1800, 1120)),
        "verification": save_crop(render_pdf_page(doc, 6), ASSET_DIR / "verification.png", crop=(0.08, 0.06, 0.92, 0.68)),
    }
    return assets


def add_card_image(slide, assets, key, left, top, width, height, title):
    add_round_rect(slide, left + 6, top + 8, width, height, RGBColor(218, 225, 235), RGBColor(218, 225, 235), line_width=0)
    add_round_rect(slide, left, top, width, height, COLORS["white"], RGBColor(184, 201, 220), line_width=0.8)
    add_text(slide, left + 20, top + 20, width - 40, 32, title, size=12.5, color=COLORS["dark"], bold=False)
    pic_left, pic_top = left + 22, top + 64
    pic_w, pic_h = width - 44, height - 78
    img_path = assets[key]
    with Image.open(img_path) as im:
        iw, ih = im.size
    target_ratio = pic_w / pic_h
    image_ratio = iw / ih
    if image_ratio >= target_ratio:
        draw_w = pic_w
        draw_h = pic_w / image_ratio
        draw_left = pic_left
        draw_top = pic_top + (pic_h - draw_h) / 2
    else:
        draw_h = pic_h
        draw_w = pic_h * image_ratio
        draw_left = pic_left + (pic_w - draw_w) / 2
        draw_top = pic_top
    slide.shapes.add_picture(str(img_path), x(draw_left), y(draw_top), width=w(draw_w), height=h(draw_h))


def build_deck(out_path: Path = OUT_PATH):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    assets = prepare_assets()

    prs = Presentation()
    prs.slide_width = Inches(SLIDE_W_IN)
    prs.slide_height = Inches(SLIDE_H_IN)
    slide = prs.slides.add_slide(prs.slide_layouts[6])

    bg = slide.background
    bg.fill.solid()
    bg.fill.fore_color.rgb = COLORS["bg"]

    add_text(slide, 0, 22, CANVAS_W, 58, "后处理模块及输出的计算报告节选", size=27, color=COLORS["dark"], bold=True, align=PP_ALIGN.CENTER)
    add_text(
        slide,
        0,
        84,
        CANVAS_W,
        36,
        "第八节点将结构化状态汇总为 Markdown 报告，并导出 PDF/HTML 结果文件",
        size=15,
        color=COLORS["muted"],
        align=PP_ALIGN.CENTER,
    )

    add_round_rect(slide, 70, 150, 710, 1115, RGBColor(252, 253, 255), RGBColor(134, 169, 225), line_width=1.6)
    add_text(slide, 105, 190, 560, 48, "A. 后处理模块执行流程", size=18, color=COLORS["blue"], bold=True)

    add_round_rect(slide, 120, 250, 230, 245, COLORS["light_blue"], RGBColor(122, 162, 220), line_width=1.1)
    add_text(slide, 145, 284, 180, 42, "前序节点状态", size=15, color=COLORS["blue"], align=PP_ALIGN.CENTER)
    state_items = ["parsed_problem", "solution_plan", "derivation", "execution_result", "verification"]
    sy = 346
    for item in state_items:
        add_round_rect(slide, 145, sy, 180, 31, COLORS["white"], RGBColor(150, 175, 210), line_width=0.7)
        add_text(slide, 148, sy + 4, 174, 23, item, size=9.5, color=COLORS["dark"], align=PP_ALIGN.CENTER)
        sy += 39

    add_arrow(slide, 350, 372, 430, 372, COLORS["blue"], width_pt=1.8)
    add_round_rect(slide, 430, 250, 280, 245, COLORS["light_green"], RGBColor(76, 165, 125), line_width=1.1)
    add_text(slide, 455, 288, 230, 42, "REPORT_PROMPT", size=16, color=COLORS["green"], align=PP_ALIGN.CENTER)
    add_multiline_text(slide, 492, 360, 160, 100, ["固定章节结构", "模板约束", "验证警告写入"], size=12.5, color=COLORS["dark"], align=PP_ALIGN.CENTER)
    add_arrow(slide, 570, 495, 500, 585, COLORS["green"], width_pt=1.8)

    add_round_rect(slide, 150, 585, 550, 200, COLORS["white"], RGBColor(95, 150, 210), line_width=1.1)
    add_text(slide, 185, 625, 270, 38, "报告内容组织", size=15, color=COLORS["blue"])
    add_multiline_text(
        slide,
        205,
        675,
        400,
        100,
        ["• 问题描述与结构参数", "• 理论推导与计算结果", "• 受力图与验证结论"],
        size=12.5,
        color=COLORS["dark"],
    )
    add_arrow(slide, 425, 785, 425, 875, COLORS["orange"], width_pt=1.8)

    add_round_rect(slide, 150, 875, 550, 210, COLORS["light_orange"], RGBColor(237, 142, 96), line_width=1.1)
    add_text(slide, 185, 915, 270, 38, "输出文件归档", size=15, color=COLORS["orange"])
    out_items = ["report.md", "report.pdf / report.html", "images/force_diagram.png"]
    for i, item in enumerate(out_items):
        yy = 970 + i * 40
        add_round_rect(slide, 205, yy, 415, 30, COLORS["white"], RGBColor(232, 170, 130), line_width=0.7)
        add_text(slide, 205, yy + 3, 415, 24, item, size=12, color=COLORS["dark"], align=PP_ALIGN.CENTER)

    add_round_rect(slide, 120, 1140, 610, 85, COLORS["white"], RGBColor(210, 95, 95), line_width=0.8)
    add_multiline_text(
        slide,
        155,
        1152,
        540,
        58,
        ["验证未通过时：优先返回第3节点重试；", "仅当达到重试上限后，才生成带警告报告。"],
        size=12,
        color=COLORS["red"],
        align=PP_ALIGN.CENTER,
    )

    add_round_rect(slide, 840, 150, 1490, 1115, RGBColor(252, 253, 255), RGBColor(107, 177, 145), line_width=1.6)
    add_text(slide, 880, 190, 700, 48, "B. report.pdf 中的部分结果展示", size=18, color=COLORS["green"], bold=True)
    add_text(slide, 880, 238, 760, 30, "示例来源：outputs/analysis_20260109_235939/report.pdf", size=12, color=COLORS["muted"])

    add_card_image(slide, assets, "member_table", 890, 290, 675, 440, "计算结果表：杆件内力")
    add_card_image(slide, assets, "reaction_disp", 1605, 290, 675, 440, "支座反力与节点位移")
    add_card_image(slide, assets, "force_diagram", 890, 785, 675, 410, "结构受力图归档")
    add_card_image(slide, assets, "verification", 1605, 785, 675, 410, "验证与检验结论")

    add_round_rect(slide, 70, 1305, 2260, 100, COLORS["white"], RGBColor(178, 195, 215), line_width=1.1)
    add_text(
        slide,
        110,
        1336,
        2040,
        34,
        "图示重点：第八节点不再求解矩阵，而是整合 state 中的结构化结果，生成可读报告并完成 PDF/HTML 导出。",
        size=14,
        color=COLORS["dark"],
    )
    add_text(slide, 110, 1375, 650, 26, "推荐图题：图xx 后处理模块及输出的计算报告节选", size=10.5, color=COLORS["muted"])

    prs.save(out_path)
    return out_path


if __name__ == "__main__":
    path = build_deck()
    print(path)
