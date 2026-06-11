# -*- coding: utf-8 -*-
"""Generate a paper figure for the post-processing report module."""
from __future__ import annotations

from pathlib import Path

import fitz
from PIL import Image, ImageDraw, ImageFont, ImageOps


ROOT = Path("E:/agent")
ANALYSIS_DIR = ROOT / "outputs" / "analysis_20260109_235939"
PDF_PATH = ANALYSIS_DIR / "report.pdf"
FORCE_PATH = ANALYSIS_DIR / "images" / "force_diagram.png"
OUT_DIR = ROOT / "outputs" / "discussion-supplement"
OUT_PATH = OUT_DIR / "postprocess_report_excerpt_fixed.png"


W, H = 2400, 1450
BG = (248, 251, 255)
BLUE = (23, 83, 173)
GREEN = (18, 126, 83)
ORANGE = (230, 98, 35)
DARK = (24, 39, 66)
MUTED = (95, 110, 135)
LINE = (190, 205, 225)
PANEL = (255, 255, 255)
LIGHT_BLUE = (235, 243, 255)
LIGHT_GREEN = (235, 250, 244)
LIGHT_ORANGE = (255, 244, 237)


FONT_CANDIDATES = {
    "regular": [
        "C:/Windows/Fonts/msyh.ttc",
        "C:/Windows/Fonts/Noto Sans SC (TrueType).otf",
        "C:/Windows/Fonts/NotoSansSC-VF.ttf",
        "C:/Windows/Fonts/simhei.ttf",
    ],
    "bold": [
        "C:/Windows/Fonts/msyhbd.ttc",
        "C:/Windows/Fonts/Noto Sans SC Bold (TrueType).otf",
        "C:/Windows/Fonts/simhei.ttf",
    ],
}


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    candidates = FONT_CANDIDATES["bold" if bold else "regular"]
    for item in candidates:
        path = Path(item)
        if path.exists():
            return ImageFont.truetype(str(path), size=size)
    return ImageFont.load_default()


F_TITLE = font(54, bold=True)
F_H = font(34, bold=True)
F_MID = font(27)
F_SMALL = font(22)
F_TINY = font(18)


def draw_centered(draw: ImageDraw.ImageDraw, xy, text: str, ft, fill=DARK) -> None:
    x1, y1, x2, y2 = xy
    bbox = draw.multiline_textbbox((0, 0), text, font=ft, spacing=6, align="center")
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.multiline_text(
        (x1 + (x2 - x1 - tw) / 2, y1 + (y2 - y1 - th) / 2),
        text,
        font=ft,
        fill=fill,
        spacing=6,
        align="center",
    )


def round_rect(draw: ImageDraw.ImageDraw, xy, r=18, fill=PANEL, outline=LINE, width=3) -> None:
    draw.rounded_rectangle(xy, radius=r, fill=fill, outline=outline, width=width)


def arrow(draw: ImageDraw.ImageDraw, x1, y1, x2, y2, color=MUTED, width=4) -> None:
    import math

    draw.line((x1, y1, x2, y2), fill=color, width=width)
    angle = math.atan2(y2 - y1, x2 - x1)
    length = 18
    spread = 0.55
    points = [
        (x2, y2),
        (x2 - length * math.cos(angle - spread), y2 - length * math.sin(angle - spread)),
        (x2 - length * math.cos(angle + spread), y2 - length * math.sin(angle + spread)),
    ]
    draw.polygon(points, fill=color)


def render_page(doc: fitz.Document, idx: int, zoom=1.35) -> Image.Image:
    pix = doc[idx].get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
    return Image.frombytes("RGB", [pix.width, pix.height], pix.samples)


def thumb_with_label(
    base: Image.Image,
    draw: ImageDraw.ImageDraw,
    content: Image.Image,
    box,
    label: str,
    crop=None,
) -> None:
    x1, y1, x2, y2 = box
    if crop:
        w, h = content.size
        cx1, cy1, cx2, cy2 = crop
        content = content.crop((int(w * cx1), int(h * cy1), int(w * cx2), int(h * cy2)))
    thumb = ImageOps.contain(content, (x2 - x1 - 24, y2 - y1 - 64), method=Image.Resampling.LANCZOS)
    draw.rounded_rectangle((x1 + 6, y1 + 8, x2 + 6, y2 + 8), radius=16, fill=(218, 225, 235))
    round_rect(draw, (x1, y1, x2, y2), r=16, fill=(255, 255, 255), outline=(184, 201, 220), width=2)
    draw.text((x1 + 20, y1 + 22), label, font=F_SMALL, fill=DARK)
    tx = x1 + (x2 - x1 - thumb.width) // 2
    ty = y1 + 58
    base.paste(thumb, (tx, ty))


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(img)

    draw.text((W / 2, 44), "后处理模块及输出的计算报告节选", font=F_TITLE, fill=DARK, anchor="mm")
    draw.text(
        (W / 2, 98),
        "第八节点将结构化状态汇总为 Markdown 报告，并导出 PDF/HTML 结果文件",
        font=F_MID,
        fill=MUTED,
        anchor="mm",
    )

    round_rect(draw, (70, 150, 780, 1265), r=26, fill=(252, 253, 255), outline=(134, 169, 225), width=4)
    draw.text((105, 190), "A. 后处理模块执行流程", font=F_H, fill=BLUE)

    round_rect(draw, (120, 250, 350, 495), r=16, fill=LIGHT_BLUE, outline=(122, 162, 220), width=3)
    draw_centered(draw, (130, 260, 340, 330), "前序节点状态", F_MID, BLUE)
    inputs = ["parsed_problem", "solution_plan", "derivation", "execution_result", "verification"]
    y = 345
    for text in inputs:
        round_rect(draw, (145, y, 325, y + 32), r=8, fill=(255, 255, 255), outline=(150, 175, 210), width=2)
        draw.text((235, y + 16), text, font=F_TINY, fill=DARK, anchor="mm")
        y += 39

    round_rect(draw, (430, 250, 710, 495), r=16, fill=LIGHT_GREEN, outline=(76, 165, 125), width=3)
    draw_centered(draw, (445, 265, 695, 330), "REPORT_PROMPT", F_MID, GREEN)
    draw_centered(draw, (455, 345, 685, 462), "固定章节结构\n模板约束\n验证警告写入", F_SMALL, DARK)
    arrow(draw, 350, 372, 430, 372, color=BLUE)

    round_rect(draw, (150, 585, 700, 785), r=18, fill=(255, 255, 255), outline=(95, 150, 210), width=3)
    draw.text((185, 625), "报告内容组织", font=F_MID, fill=BLUE)
    for i, text in enumerate(["问题描述与结构参数", "理论推导与计算结果", "受力图与验证结论"]):
        draw.text((205, 672 + i * 38), "• " + text, font=F_SMALL, fill=DARK)
    arrow(draw, 570, 495, 500, 585, color=GREEN)

    round_rect(draw, (150, 875, 700, 1085), r=18, fill=LIGHT_ORANGE, outline=(237, 142, 96), width=3)
    draw.text((185, 915), "输出文件归档", font=F_MID, fill=ORANGE)
    for i, text in enumerate(["report.md", "report.pdf / report.html", "images/force_diagram.png"]):
        round_rect(draw, (205, 970 + i * 40, 620, 1000 + i * 40), r=8, fill=(255, 255, 255), outline=(232, 170, 130), width=2)
        draw.text((412, 985 + i * 40), text, font=F_SMALL, fill=DARK, anchor="mm")
    arrow(draw, 425, 785, 425, 875, color=ORANGE)

    round_rect(draw, (120, 1140, 730, 1225), r=14, fill=(255, 255, 255), outline=(210, 95, 95), width=2)
    draw_centered(
        draw,
        (140, 1150, 710, 1215),
        "验证未通过时：优先返回第3节点重试；\n仅当达到重试上限后，才生成带警告报告。",
        F_SMALL,
        (150, 50, 50),
    )

    round_rect(draw, (840, 150, 2330, 1265), r=26, fill=(252, 253, 255), outline=(107, 177, 145), width=4)
    draw.text((880, 190), "B. report.pdf 中的部分结果展示", font=F_H, fill=GREEN)
    draw.text((880, 233), "示例来源：outputs/analysis_20260109_235939/report.pdf", font=F_SMALL, fill=MUTED)

    doc = fitz.open(str(PDF_PATH))
    p5 = render_page(doc, 4)
    p6 = render_page(doc, 5)
    p7 = render_page(doc, 6)
    force = Image.open(FORCE_PATH).convert("RGB")

    thumb_with_label(img, draw, p5, (890, 290, 1565, 730), "计算结果表：杆件内力", crop=(0, 0.38, 1, 0.98))
    thumb_with_label(img, draw, p6, (1605, 290, 2280, 730), "支座反力与节点位移", crop=(0, 0.0, 1, 0.72))
    thumb_with_label(img, draw, force, (890, 785, 1565, 1195), "结构受力图归档")
    thumb_with_label(img, draw, p7, (1605, 785, 2280, 1195), "验证与检验结论", crop=(0, 0.0, 1, 0.75))

    round_rect(draw, (70, 1305, 2330, 1405), r=18, fill=(255, 255, 255), outline=(178, 195, 215), width=3)
    draw.text(
        (110, 1340),
        "图示重点：第八节点不再求解矩阵，而是整合 state 中的结构化结果，生成可读报告并完成 PDF/HTML 导出。",
        font=F_MID,
        fill=DARK,
    )
    draw.text((110, 1380), "推荐图题：图xx  后处理模块及输出的计算报告节选", font=F_SMALL, fill=MUTED)

    img.save(OUT_PATH, quality=95)
    print(OUT_PATH)


if __name__ == "__main__":
    main()
