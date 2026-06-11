# -*- coding: utf-8 -*-
"""Generate an SVG paper figure for the post-processing report module."""
from __future__ import annotations

import base64
import html
import io
from pathlib import Path

import fitz
from PIL import Image, ImageOps


ROOT = Path("E:/agent")
ANALYSIS_DIR = ROOT / "outputs" / "analysis_20260109_235939"
PDF_PATH = ANALYSIS_DIR / "report.pdf"
FORCE_PATH = ANALYSIS_DIR / "images" / "force_diagram.png"
OUT_DIR = ROOT / "outputs" / "discussion-supplement"
OUT_PATH = OUT_DIR / "postprocess_report_excerpt_fixed.svg"


W, H = 2400, 1450
BG = "#F8FBFF"
BLUE = "#1753AD"
GREEN = "#127E53"
ORANGE = "#E66223"
DARK = "#182742"
MUTED = "#5F6E87"
LINE = "#BECDD9"
PANEL = "#FFFFFF"
LIGHT_BLUE = "#EBF3FF"
LIGHT_GREEN = "#EBFAF4"
LIGHT_ORANGE = "#FFF4ED"
RED_TEXT = "#963232"

FONT = "'Microsoft YaHei','Noto Sans SC','SimHei',Arial,sans-serif"
MONO = "Consolas,'Microsoft YaHei',monospace"


def esc(text: str) -> str:
    return html.escape(str(text), quote=True)


class Svg:
    def __init__(self) -> None:
        self.parts: list[str] = [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
            "<defs>",
            '<filter id="shadow" x="-8%" y="-8%" width="116%" height="116%">'
            '<feDropShadow dx="6" dy="8" stdDeviation="0" flood-color="#DAE1EB" flood-opacity="1"/>'
            "</filter>",
            '<marker id="arrow-blue" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
            f'<path d="M 0 0 L 10 5 L 0 10 z" fill="{BLUE}"/></marker>',
            '<marker id="arrow-green" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
            f'<path d="M 0 0 L 10 5 L 0 10 z" fill="{GREEN}"/></marker>',
            '<marker id="arrow-orange" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
            f'<path d="M 0 0 L 10 5 L 0 10 z" fill="{ORANGE}"/></marker>',
            "</defs>",
            f'<rect width="{W}" height="{H}" fill="{BG}"/>',
        ]

    def add(self, text: str) -> None:
        self.parts.append(text)

    def rect(self, x: int, y: int, w: int, h: int, r: int = 16, fill: str = PANEL, stroke: str = LINE, sw: int = 3, shadow: bool = False) -> None:
        filt = ' filter="url(#shadow)"' if shadow else ""
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" ry="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{filt}/>')

    def text(self, x: float, y: float, text: str, size: int, fill: str = DARK, weight: int | str = 400, anchor: str = "start", family: str = FONT) -> None:
        self.add(
            f'<text x="{x}" y="{y}" font-family="{family}" font-size="{size}" font-weight="{weight}" '
            f'fill="{fill}" text-anchor="{anchor}">{esc(text)}</text>'
        )

    def multiline(self, x: float, y: float, lines: list[str], size: int, fill: str = DARK, weight: int | str = 400, anchor: str = "start", line_gap: int = 1) -> None:
        self.add(
            f'<text x="{x}" y="{y}" font-family="{FONT}" font-size="{size}" font-weight="{weight}" fill="{fill}" text-anchor="{anchor}">'
        )
        for i, line in enumerate(lines):
            dy = 0 if i == 0 else size + line_gap
            self.add(f'<tspan x="{x}" dy="{dy}">{esc(line)}</tspan>')
        self.add("</text>")

    def centered_multiline(self, x: float, y: float, lines: list[str], size: int, fill: str = DARK, weight: int | str = 400, line_gap: int = 6) -> None:
        total = len(lines) * size + (len(lines) - 1) * line_gap
        start_y = y - total / 2 + size
        self.multiline(x, start_y, lines, size, fill, weight, anchor="middle", line_gap=line_gap)

    def line(self, x1: int, y1: int, x2: int, y2: int, color: str, sw: int = 4, marker: str | None = None) -> None:
        marker_attr = f' marker-end="url(#{marker})"' if marker else ""
        self.add(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{sw}" stroke-linecap="round"{marker_attr}/>')

    def image(self, x: int, y: int, w: int, h: int, href: str) -> None:
        self.add(f'<image x="{x}" y="{y}" width="{w}" height="{h}" href="{href}" preserveAspectRatio="xMidYMid meet"/>')

    def finish(self) -> str:
        return "\n".join(self.parts + ["</svg>\n"])


def image_to_data_uri(image: Image.Image) -> str:
    out = io.BytesIO()
    image.save(out, format="PNG", optimize=True)
    encoded = base64.b64encode(out.getvalue()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def render_page(doc: fitz.Document, idx: int, zoom: float = 1.8) -> Image.Image:
    pix = doc[idx].get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
    return Image.frombytes("RGB", [pix.width, pix.height], pix.samples)


def crop_fraction(image: Image.Image, crop: tuple[float, float, float, float] | None) -> Image.Image:
    if not crop:
        return image
    w, h = image.size
    x1, y1, x2, y2 = crop
    return image.crop((int(w * x1), int(h * y1), int(w * x2), int(h * y2)))


def thumbnail_data_uri(image: Image.Image, max_size: tuple[int, int], crop=None) -> str:
    image = crop_fraction(image, crop)
    thumb = ImageOps.contain(image, max_size, method=Image.Resampling.LANCZOS)
    return image_to_data_uri(thumb)


def screenshot_card(svg: Svg, x: int, y: int, w: int, h: int, label: str, image: Image.Image, crop=None) -> None:
    svg.rect(x + 6, y + 8, w, h, r=16, fill="#DAE1EB", stroke="#DAE1EB", sw=0)
    svg.rect(x, y, w, h, r=16, fill="#FFFFFF", stroke="#B8C9DC", sw=2)
    svg.text(x + 20, y + 40, label, 22)
    max_w = w - 24
    max_h = h - 64
    href = thumbnail_data_uri(image, (max_w, max_h), crop=crop)
    svg.image(x + 12, y + 58, max_w, max_h, href)


def draw_left_flow(svg: Svg) -> None:
    svg.rect(70, 150, 710, 1115, r=26, fill="#FCFDFF", stroke="#86A9E1", sw=4)
    svg.text(105, 224, "(a) 后处理模块执行流程", 34, BLUE, 700)

    svg.rect(120, 250, 230, 245, r=16, fill=LIGHT_BLUE, stroke="#7AA2DC", sw=3)
    svg.centered_multiline(235, 306, ["前序节点状态"], 27, BLUE, 600)
    inputs = ["parsed_problem", "solution_plan", "derivation", "execution_result", "verification"]
    y = 345
    for item in inputs:
        svg.rect(145, y, 180, 32, r=8, fill="#FFFFFF", stroke="#96AFD2", sw=2)
        svg.text(235, y + 22, item, 18, DARK, anchor="middle", family=MONO)
        y += 39

    svg.rect(430, 250, 280, 245, r=16, fill=LIGHT_GREEN, stroke="#4CA57D", sw=3)
    svg.centered_multiline(575, 306, ["REPORT_PROMPT"], 27, GREEN, 600)
    svg.centered_multiline(570, 405, ["固定章节结构", "模板约束", "验证警告写入"], 22, DARK)
    svg.line(350, 372, 425, 372, BLUE, sw=5, marker="arrow-blue")

    svg.rect(150, 585, 550, 200, r=18, fill="#FFFFFF", stroke="#5F96D2", sw=3)
    svg.text(185, 650, "报告内容组织", 27, BLUE, 600)
    for i, item in enumerate(["问题描述与结构参数", "理论推导与计算结果", "受力图与验证结论"]):
        svg.text(205, 700 + i * 38, f"• {item}", 22, DARK)
    svg.line(570, 495, 505, 580, GREEN, sw=5, marker="arrow-green")

    svg.rect(150, 875, 550, 210, r=18, fill=LIGHT_ORANGE, stroke="#ED8E60", sw=3)
    svg.text(185, 940, "输出文件归档", 27, ORANGE, 600)
    for i, item in enumerate(["report.md", "report.pdf / report.html", "images/force_diagram.png"]):
        yy = 970 + i * 40
        svg.rect(205, yy, 415, 30, r=8, fill="#FFFFFF", stroke="#E8AA82", sw=2)
        svg.text(412, yy + 21, item, 22, DARK, anchor="middle", family=MONO)
    svg.line(425, 785, 425, 870, ORANGE, sw=5, marker="arrow-orange")

    svg.rect(120, 1140, 610, 85, r=14, fill="#FFFFFF", stroke="#D25F5F", sw=2)
    svg.centered_multiline(
        425,
        1186,
        ["验证未通过时：优先返回第3节点重试；", "仅当达到重试上限后，才生成带警告报告。"],
        22,
        RED_TEXT,
    )


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    svg = Svg()
    svg.text(W / 2, 64, "后处理模块及输出的计算报告节选", 54, DARK, 700, anchor="middle")
    svg.text(W / 2, 118, "第八节点将结构化状态汇总为 Markdown 报告，并导出 PDF/HTML 结果文件", 27, MUTED, anchor="middle")

    draw_left_flow(svg)

    svg.rect(840, 150, 1490, 1115, r=26, fill="#FCFDFF", stroke="#6BB191", sw=4)
    svg.text(880, 224, "(b) report.pdf 中的部分结果展示", 34, GREEN, 700)
    svg.text(880, 268, "示例来源：outputs/analysis_20260109_235939/report.pdf", 22, MUTED)

    doc = fitz.open(str(PDF_PATH))
    p5 = render_page(doc, 4)
    p6 = render_page(doc, 5)
    p7 = render_page(doc, 6)
    force = Image.open(FORCE_PATH).convert("RGB")

    screenshot_card(svg, 890, 310, 675, 420, "计算结果表：杆件内力", p5, crop=(0, 0.38, 1, 0.98))
    screenshot_card(svg, 1605, 310, 675, 420, "支座反力与节点位移", p6, crop=(0, 0.0, 1, 0.72))
    screenshot_card(svg, 890, 785, 675, 410, "结构受力图归档", force)
    screenshot_card(svg, 1605, 785, 675, 410, "验证与检验结论", p7, crop=(0, 0.0, 1, 0.75))

    svg.rect(70, 1305, 2260, 100, r=18, fill="#FFFFFF", stroke="#B2C3D7", sw=3)
    svg.text(110, 1350, "图示重点：第八节点不再求解矩阵，而是整合 state 中的结构化结果，生成可读报告并完成 PDF/HTML 导出。", 27, DARK)
    svg.text(110, 1390, "推荐图题：图xx  后处理模块及输出的计算报告节选", 22, MUTED)

    OUT_PATH.write_text(svg.finish(), encoding="utf-8")
    print(OUT_PATH)


if __name__ == "__main__":
    main()
