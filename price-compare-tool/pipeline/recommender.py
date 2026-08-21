"""性价比推荐标注。

综合 价格(越低越好) / 销量(越高越好) / 店铺评分(越高越好) 三项 min-max 归一化,
加权求和得到 value_score(0-1,越大越值)。

权重默认 价格 0.5 / 销量 0.3 / 评分 0.2。
推荐标签:
    best_value  — value_score >= 0.7 且价格在同平台 low 段
    good_value  — value_score >= 0.5
    low_price   — 价格在 p25 分位以下
    hot_pick    — 销量在 p75 分位以上
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from scrapers.base import Product


def _minmax(values: list[float]) -> list[float]:
    if not values:
        return []
    lo, hi = min(values), max(values)
    if hi - lo < 1e-9:
        return [0.5] * len(values)
    return [(v - lo) / (hi - lo) for v in values]


def annotate_recommendations(
    products: list[Product],
    comparison: dict[str, Any] | None = None,
    weights: tuple[float, float, float] = (0.5, 0.3, 0.2),
) -> list[Product]:
    """为每个商品计算性价比得分并打标签。

    Args:
        products:    已排序的商品列表
        comparison:  comparator.build_comparison 输出(用于 tier 标签),可选
        weights:     (价格权重, 销量权重, 评分权重)

    Returns:
        新的商品列表,每个 Product 增加 value_score 与 recommendations 字段
        (用 dataclasses.replace 附加属性;Product 是 dataclass 无法动态加字段,
         这里把结果挂到 __dict__ 上以兼容 to_dict 序列化)
    """
    if not products:
        return []

    prices = [p.price for p in products]
    sales = [float(p.sales) for p in products]
    scores = [p.shop_score for p in products]

    # min-max 归一化:价格反向(越低越好)
    price_norm_inv = [1.0 - v for v in _minmax(prices)]
    sales_norm = _minmax(sales)
    score_norm = _minmax(scores)

    w_price, w_sales, w_score = weights
    # 销量数据常用 log 缩放避免头部垄断
    import math
    sales_log_norm = _minmax([math.log1p(s) for s in sales])

    # 价格分位(用于 low_price 标签)
    sorted_prices = sorted(prices)
    p25 = _quantile(sorted_prices, 0.25)
    p75_sales = _quantile(sorted(sales), 0.75)

    # 平台内 tier 表(用于 best_value 标签)
    tier_map: dict[str, str] = {}
    if comparison:
        for row in comparison.get("per_product", []):
            tier_map[row["product_id"]] = row.get("price_tier", "mid")

    out: list[Product] = []
    for i, p in enumerate(products):
        value_score = (
            w_price * price_norm_inv[i]
            + w_sales * sales_log_norm[i]
            + w_score * score_norm[i]
        )
        value_score = round(value_score, 4)

        tags: list[str] = []
        if value_score >= 0.7 and tier_map.get(p.product_id) == "low":
            tags.append("best_value")
        if value_score >= 0.5:
            tags.append("good_value")
        if p.price <= p25:
            tags.append("low_price")
        if p.sales >= p75_sales:
            tags.append("hot_pick")

        new_p = replace(p)
        # dataclass 不允许加属性,挂到 __dict__
        new_p.__dict__["value_score"] = value_score
        new_p.__dict__["recommendations"] = tags
        out.append(new_p)
    return out


def _quantile(sorted_data: list[float], q: float) -> float:
    if not sorted_data:
        return 0.0
    if len(sorted_data) == 1:
        return sorted_data[0]
    pos = q * (len(sorted_data) - 1)
    lo = int(pos)
    hi = min(lo + 1, len(sorted_data) - 1)
    frac = pos - lo
    return sorted_data[lo] * (1 - frac) + sorted_data[hi] * frac
