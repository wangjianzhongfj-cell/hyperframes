"""数据清洗与去重。

职责:
- 丢弃标题 / 价格缺失的商品
- 规范数值类型(价格、销量、评分转 float / int)
- 同标题同价格视为重复,保留销量最高的一条
- 去除明显异常(价格 ≤ 0、标题长度 < 4)

输入输出都是 list[Product],纯函数,不改原列表。
"""

from __future__ import annotations

from dataclasses import replace

from scrapers.base import Product


def clean_and_dedup(products: list[Product]) -> list[Product]:
    """清洗并去重商品列表。

    Args:
        products: 原始商品列表

    Returns:
        清洗后的新列表(原列表不变)
    """
    cleaned: list[Product] = []
    seen_keys: set[tuple[str, float]] = set()

    for p in products:
        # 规范字段
        title = (p.title or "").strip()
        try:
            price = round(float(p.price), 2)
        except (TypeError, ValueError):
            continue
        try:
            sales = int(p.sales or 0)
        except (TypeError, ValueError):
            sales = 0
        try:
            score = round(float(p.shop_score or 0.0), 2)
        except (TypeError, ValueError):
            score = 0.0
        try:
            original = round(float(p.original_price or price), 2)
        except (TypeError, ValueError):
            original = price

        # 异常过滤
        if not title or len(title) < 4:
            continue
        if price <= 0 or price > 999999:
            continue

        norm = replace(p, title=title, price=price, sales=sales,
                       shop_score=score, original_price=original)

        # 去重键:标题前 30 字 + 价格(避免同款不同规格的误杀)
        key = (title[:30], price)
        if key in seen_keys:
            # 命中重复,只保留销量更大的
            for i, existing in enumerate(cleaned):
                if (existing.title[:30], existing.price) == key and existing.sales < sales:
                    cleaned[i] = norm
                    break
            continue
        seen_keys.add(key)
        cleaned.append(norm)

    return cleaned
