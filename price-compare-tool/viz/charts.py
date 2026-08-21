"""matplotlib 离线图表生成。

生成两张 PNG:
    chart_price.png   — 各平台最低价/平均价/最高价分组柱状图
    chart_trend.png   — 价格区间直方图(堆叠分平台)

用 Agg 后端避免无显示环境报错;中文字体退化到英文标签避免缺字方块。
"""

from __future__ import annotations

import os
from typing import Any

# 必须在 import pyplot 之前设置 Agg 后端(无显示环境)
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

# 中文字体配置:尝试常见中文字体,失败则用英文标签
_HAS_CN_FONT = False
for f in ("Noto Sans CJK SC", "WenQuanYi Zen Hei", "Microsoft YaHei",
          "PingFang SC", "SimHei", "Arial Unicode MS"):
    try:
        matplotlib.font_manager.findfont(f, fallback_to_default=False)
        plt.rcParams["font.family"] = f
        _HAS_CN_FONT = True
        break
    except Exception:  # noqa: BLE001
        continue


# 平台颜色与标签(常量统一放在 viz.constants,避免循环依赖)
from .constants import PLATFORM_COLORS, PLATFORM_LABELS


def render_charts(result: dict[str, Any], out_dir: str) -> dict[str, str]:
    """生成两张 PNG 图表。

    Args:
        result: pipeline.run 输出
        out_dir: 输出目录

    Returns:
        {chart_name: file_path}
    """
    os.makedirs(out_dir, exist_ok=True)
    paths: dict[str, str] = {}
    paths["chart_price"] = _render_price_compare(result, os.path.join(out_dir, "chart_price.png"))
    paths["chart_trend"] = _render_trend_histogram(result, os.path.join(out_dir, "chart_trend.png"))
    return paths


def _render_price_compare(result: dict[str, Any], out_path: str) -> str:
    stats = result.get("comparison", {}).get("stats", [])
    if not stats:
        # 空数据仍生成占位图
        fig, ax = plt.subplots(figsize=(8, 4))
        ax.text(0.5, 0.5, "No data", ha="center", va="center")
        ax.axis("off")
        fig.savefig(out_path, dpi=120, bbox_inches="tight")
        plt.close(fig)
        return out_path

    labels = [PLATFORM_LABELS.get(s["platform"], s["platform"]) for s in stats]
    mins = [s["min_price"] for s in stats]
    avgs = [s["avg_price"] for s in stats]
    maxs = [s["max_price"] for s in stats]
    colors = [PLATFORM_COLORS.get(s["platform"], "#888") for s in stats]

    import numpy as np
    x = np.arange(len(labels))
    width = 0.25

    fig, ax = plt.subplots(figsize=(9, 5))
    b1 = ax.bar(x - width, mins, width, label="Min", color=colors, alpha=0.55)
    b2 = ax.bar(x, avgs, width, label="Avg", color=colors, alpha=0.85)
    b3 = ax.bar(x + width, maxs, width, label="Max", color=colors, alpha=1.0)

    ax.set_title(f'Price Comparison — "{result.get("keyword", "")}"', fontsize=13)
    ax.set_xlabel("Platform" if not _HAS_CN_FONT else "平台")
    ax.set_ylabel("Price (¥)" if not _HAS_CN_FONT else "价格 (¥)")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.legend()
    ax.grid(axis="y", linestyle="--", alpha=0.3)

    # 数值标签
    for bars in (b1, b2, b3):
        for bar in bars:
            h = bar.get_height()
            ax.annotate(f"¥{h:.0f}", xy=(bar.get_x() + bar.get_width() / 2, h),
                        xytext=(0, 3), textcoords="offset points",
                        ha="center", fontsize=8)
    fig.tight_layout()
    fig.savefig(out_path, dpi=120, bbox_inches="tight")
    plt.close(fig)
    return out_path


def _render_trend_histogram(result: dict[str, Any], out_path: str) -> str:
    trends = result.get("trends", {})
    bins = trends.get("bins", [])
    if not bins:
        fig, ax = plt.subplots(figsize=(9, 4.5))
        ax.text(0.5, 0.5, "No data", ha="center", va="center")
        ax.axis("off")
        fig.savefig(out_path, dpi=120, bbox_inches="tight")
        plt.close(fig)
        return out_path

    import numpy as np
    labels = [f"¥{b['range'][0]:.0f}-{b['range'][1]:.0f}" for b in bins]
    platforms_order = ["jd", "taobao", "pdd"]
    series = {pf: [b["platforms"].get(pf, 0) for b in bins] for pf in platforms_order}

    x = np.arange(len(labels))
    width = 0.65
    fig, ax = plt.subplots(figsize=(10, 5))
    bottom = np.zeros(len(labels))
    for pf in platforms_order:
        vals = np.array(series[pf], dtype=float)
        ax.bar(x, vals, width, bottom=bottom,
               label=PLATFORM_LABELS.get(pf, pf),
               color=PLATFORM_COLORS.get(pf, "#888"), alpha=0.85)
        bottom += vals

    ax.set_title(f'Price Distribution — "{result.get("keyword", "")}"', fontsize=13)
    ax.set_xlabel("Price range (¥)" if not _HAS_CN_FONT else "价格区间 (¥)")
    ax.set_ylabel("Product count" if not _HAS_CN_FONT else "商品数量")
    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=20, ha="right")
    ax.legend()
    ax.grid(axis="y", linestyle="--", alpha=0.3)

    # 中位线
    median = trends.get("overall_median")
    if median:
        ax.axvline(x=len(bins) / 2 - 0.5, color="#888", linestyle=":", alpha=0.4)
    fig.tight_layout()
    fig.savefig(out_path, dpi=120, bbox_inches="tight")
    plt.close(fig)
    return out_path
