"""跨平台横向对比。

按平台聚合统计:商品数、最低价、最高价、平均价、中位价、销量总和、平均店铺评分。
再为每个商品标注它在所属平台的相对价位(低价段 / 中段 / 高价段)。
"""

from __future__ import annotations

import statistics
from dataclasses import asdict, dataclass, field
from typing import Any

from scrapers.base import Product


@dataclass
class PlatformStat:
    """单平台聚合统计。"""
    platform: str
    count: int = 0
    min_price: float = 0.0
    max_price: float = 0.0
    avg_price: float = 0.0
    median_price: float = 0.0
    total_sales: int = 0
    avg_shop_score: float = 0.0
    avg_price_rank: float = 0.0  # 平均价位的全国排名比例(0=最便宜 1=最贵)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def build_comparison(products: list[Product]) -> dict[str, Any]:
    """生成跨平台对比统计。

    Args:
        products: 已清洗的商品列表

    Returns:
        dict:
          stats:        list[PlatformStat],按 avg_price 升序
          per_product:  每个商品的 {product_id, platform, price_tier}
                        price_tier ∈ {"low", "mid", "high"} 平台内三段
    """
    by_platform: dict[str, list[Product]] = {}
    for p in products:
        by_platform.setdefault(p.platform, []).append(p)

    stats: list[PlatformStat] = []
    per_product: list[dict[str, Any]] = []

    for platform, items in by_platform.items():
        prices = [p.price for p in items]
        sales = [p.sales for p in items]
        scores = [p.shop_score for p in items if p.shop_score > 0]
        st = PlatformStat(
            platform=platform,
            count=len(items),
            min_price=round(min(prices), 2),
            max_price=round(max(prices), 2),
            avg_price=round(statistics.mean(prices), 2),
            median_price=round(statistics.median(prices), 2),
            total_sales=sum(sales),
            avg_shop_score=round(statistics.mean(scores), 2) if scores else 0.0,
        )
        stats.append(st)

        # 平台内三段价位标注
        sorted_prices = sorted(prices)
        n = len(sorted_prices)
        if n >= 3:
            q1 = sorted_prices[n // 3]
            q2 = sorted_prices[(2 * n) // 3]
        else:
            q1 = q2 = sorted_prices[-1] if sorted_prices else 0.0

        for p in items:
            if p.price <= q1:
                tier = "low"
            elif p.price <= q2:
                tier = "mid"
            else:
                tier = "high"
            per_product.append({
                "product_id": p.product_id,
                "platform": p.platform,
                "price_tier": tier,
            })

    # 平均价位全国排名
    sorted_stats = sorted(stats, key=lambda s: s.avg_price)
    for rank_i, st in enumerate(sorted_stats):
        st.avg_price_rank = round(rank_i / max(1, len(sorted_stats) - 1), 3) if len(sorted_stats) > 1 else 0.0

    return {
        "stats": [s.to_dict() for s in sorted_stats],
        "per_product": per_product,
    }
