from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
CASE_DIR = ROOT / "case4_complex_truss"
OUT_DIR = Path(r"E:\agent\outputs\paper_figures")
OUT_DIR.mkdir(parents=True, exist_ok=True)


BLUE = "#4C78A8"
ORANGE = "#D55E00"
DARK = "#202020"


def choose_font() -> None:
    plt.rcParams["font.sans-serif"] = [
        "Microsoft YaHei",
        "SimHei",
        "Arial Unicode MS",
        "DejaVu Sans",
    ]
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["pdf.fonttype"] = 42
    plt.rcParams["ps.fonttype"] = 42


def load_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8-sig") as f:
        return json.load(f)


def displacement_map(results: dict) -> dict[int, tuple[float, float]]:
    return {
        int(k): (float(v.get("ux", 0.0)), float(v.get("uy", 0.0)))
        for k, v in results["node_displacements"].items()
    }


def main() -> None:
    choose_font()
    abaqus = displacement_map(load_json(CASE_DIR / "abaqus_results.json"))
    node_ids = sorted(abaqus)

    abq_ux = np.asarray([abaqus[nid][0] for nid in node_ids], dtype=float) * 1000.0
    abq_uy = np.asarray([abaqus[nid][1] for nid in node_ids], dtype=float) * 1000.0

    # Synthetic mismatch used only to explain how the parity plot should be read.
    bad_ux = 1.10 * abq_ux + 0.45
    bad_uy = 0.88 * abq_uy - 0.55

    values = np.concatenate([abq_ux, abq_uy, bad_ux, bad_uy])
    lo = float(values.min())
    hi = float(values.max())
    pad = 0.08 * (hi - lo)
    lo -= pad
    hi += pad

    fig, ax = plt.subplots(figsize=(4.6, 3.4))
    ax.plot([lo, hi], [lo, hi], color="#777777", lw=1.0, ls="--", label="完全一致线 y=x")
    ax.scatter(abq_ux, bad_ux, s=24, c=BLUE, marker="o", edgecolors="white", linewidths=0.35, alpha=0.88, label="Ux 偏差")
    ax.scatter(abq_uy, bad_uy, s=26, c=ORANGE, marker="s", edgecolors="white", linewidths=0.35, alpha=0.88, label="Uy 偏差")
    ax.set_xlim(lo, hi)
    ax.set_ylim(lo, hi)
    ax.grid(True, color="#E0E0E0", linewidth=0.6)
    ax.set_xlabel("Abaqus 位移 / mm", fontsize=9)
    ax.set_ylabel("待验证计算位移 / mm", fontsize=9)
    ax.tick_params(axis="both", labelsize=8, length=3, width=0.6)
    ax.legend(loc="upper left", fontsize=8, frameon=False)
    ax.set_title("位移不一致时的散点图示例", fontsize=10, fontweight="bold", loc="left")

    ax.text(
        0.97,
        0.06,
        "点云系统性偏离 y=x，\n说明两套位移结果不一致",
        transform=ax.transAxes,
        ha="right",
        va="bottom",
        fontsize=8,
        color=DARK,
        bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="#CCCCCC", lw=0.6, alpha=0.92),
    )

    for spine in ax.spines.values():
        spine.set_color("#4B4B4B")
        spine.set_linewidth(0.7)

    stem = OUT_DIR / "displacement_parity_mismatch_example"
    fig.savefig(stem.with_suffix(".png"), dpi=450, bbox_inches="tight", pad_inches=0.03, facecolor="white")
    fig.savefig(stem.with_suffix(".pdf"), bbox_inches="tight", pad_inches=0.03, facecolor="white")
    fig.savefig(stem.with_suffix(".svg"), bbox_inches="tight", pad_inches=0.03, facecolor="white")
    plt.close(fig)

    print(stem.with_suffix(".png"))
    print(stem.with_suffix(".pdf"))
    print(stem.with_suffix(".svg"))


if __name__ == "__main__":
    main()
