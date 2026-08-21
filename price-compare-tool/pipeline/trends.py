"""价格趋势与分布分析。

输出价格区间直方图、平台价差、价格分位等。供图表渲染与报告使用。
"""

from __future__ import annotations

import statistics
from dataclasses import asdict, dataclass
from typing import Any

from scrapers.base import Product


@dataclass
class TrendReport:
    """价格趋势报告。"""
    overall_min: float = 0.0
    overall_max: float = 0.0
    overall_avg: float = 0.0
    overall_median: float = 0.0
    overall_std: float = 0.0           # 全样本标准差(价差波动)
    bins: list[dict[str, Any]] = None  # 价格区间直方图 [{range, count, platforms}]
    quantiles: dict[str, float] = None  # 价格分位 {p10, p25, p50, p75, p90}

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _quantile(sorted_data: list[float], q: float) -> float:
    """简单线性插值分位。"""
    if not sorted_data:
        return 0.0
    if len(sorted_data) == 1:
        return sorted_data[0]
    pos = q * (len(sorted_data) - 1)
    lo = int(pos)
    hi = min(lo + 1, len(sorted_data) - 1)
    frac = pos - lo
    return round(sorted_data[lo] * (1 - frac) + sorted_data[hi] * frac, 2)


def build_trends(products: list[Product], bin_count: int = 8) -> dict[str, Any]:
    """生成价格趋势报告。

    Args:
        products:  商品列表
        bin_count: 价格直方图分桶数

    Returns:
        dict,可序列化为 JSON
    """
    prices = [p.price for p in products]
    if not prices:
        return TrendReport().to_dict()

    sorted_prices = sorted(prices)
    p_min, p_max = sorted_prices[0], sorted_prices[-1]

    # 等宽分桶
    span = max(1e-6, p_max - p_min)
    bin_width = span / bin_count
    bins: list[dict[str, Any]] = []
    for i in range(bin_count):
        lo = p_min + i * bin_width
        hi = lo + bin_width
        in_bin = [p for p in products if lo <= p.price < hi or (i == bin_count - 1 and p.price == hi)]
        platform_count: dict[str, int] = {}
        for pp in in_bin:
            platform_count[pp.platform] = platform_count.get(pp.platform, 0) + 1
        bins.append({
            "range": [round(lo, 2), round(hi, 2)],
            "count": len(in_bin),
            "platforms": platform_count,
        })

    std = statistics.pstdev(prices) if len(prices) > 1 else 0.0
    report = TrendReport(
        overall_min=round(p_min, 2),
        overall_max=round(p_max, 2),
        overall_avg=round(statistics.mean(prices), 2),
        overall_median=round(statistics.median(prices), 2),
        overall_std=round(std, 2),
        bins=bins,
        quantiles={
            "p10": _quantile(sorted_prices, 0.10),
            "p25": _quantile(sorted_prices, 0.25),
            "p50": _quantile(sorted_prices, 0.50),
            "p75": _quantile(sorted_prices, 0.75),
            "p90": _quantile(sorted_prices, 0.90),
        },
    )
    return report.to_dict()
