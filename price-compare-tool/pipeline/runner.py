"""管道编排器。

把采集 → 清洗 → 排序 → 对比 → 趋势 → 推荐 串联成一个 run(keyword) 调用。
供 CLI 与 FastAPI 后端复用。
"""

from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from scrapers.base import Product, ScraperResult
from scrapers import PLATFORM_SCRAPERS

from .cleaner import clean_and_dedup
from .sorter import sort_by_price
from .comparator import build_comparison
from .trends import build_trends
from .recommender import annotate_recommendations


# 默认平台顺序(京东 → 淘宝 → 拼多多)
DEFAULT_PLATFORMS = ("jd", "taobao", "pdd")


def run(
    keyword: str,
    platforms: list[str] | None = None,
    limit: int = 20,
    demo_only: bool = False,
    timeout: float = 5.0,
    parallel: bool = True,
) -> dict[str, Any]:
    """完整采集与对比流程。

    Args:
        keyword:     搜索关键词
        platforms:   参与平台列表,默认 ["jd", "taobao", "pdd"]
        limit:       每平台抓取上限
        demo_only:   True=跳过真实抓取,直接用演示数据
        timeout:     单平台抓取超时(秒),真实抓取失败后立即降级
        parallel:    True=多平台并行采集(总耗时≈最慢平台)

    Returns:
        完整结果字典,字段:
            keyword, generated_at, sources (per-platform ScraperResult 摘要),
            products (排序+推荐后的商品列表),
            comparison, trends, summary
    """
    start = time.time()
    platforms = platforms or list(DEFAULT_PLATFORMS)
    targets = [pf for pf in platforms if pf in PLATFORM_SCRAPERS]

    def _scrape(pf: str) -> ScraperResult:
        scraper = PLATFORM_SCRAPERS[pf](allow_demo=True, timeout=timeout)
        return scraper.search(keyword, limit=limit)

    sources: list[ScraperResult] = []
    if parallel and len(targets) > 1:
        with ThreadPoolExecutor(max_workers=len(targets)) as pool:
            sources = list(pool.map(_scrape, targets))
        # 保持平台顺序
        order = {pf: i for i, pf in enumerate(targets)}
        sources.sort(key=lambda s: order.get(s.platform, 99))
    else:
        for pf in targets:
            sources.append(_scrape(pf))

    all_products: list[Product] = []
    for s in sources:
        all_products.extend(s.products)

    # 清洗去重
    cleaned = clean_and_dedup(all_products)
    # 价格升序排序
    sorted_products = sort_by_price(cleaned, ascending=True)
    # 横向对比
    comparison = build_comparison(sorted_products)
    # 趋势
    trends = build_trends(sorted_products)
    # 推荐
    recommended = annotate_recommendations(sorted_products, comparison=comparison)

    # 汇总
    n_demo = sum(1 for p in recommended if p.is_demo)
    summary = {
        "total_products": len(recommended),
        "platforms": [s.platform for s in sources],
        "demo_count": n_demo,
        "real_count": len(recommended) - n_demo,
        "all_demo": n_demo == len(recommended) and len(recommended) > 0,
        "min_price": recommended[0].price if recommended else 0.0,
        "max_price": recommended[-1].price if recommended else 0.0,
        "elapsed_seconds": round(time.time() - start, 3),
    }

    return {
        "keyword": keyword,
        "generated_at": int(time.time()),
        "sources": [
            {
                "platform": s.platform,
                "ok": s.ok,
                "demo": s.demo,
                "error": s.error,
                "count": len(s.products),
                "elapsed": s.elapsed,
            }
            for s in sources
        ],
        "products": [_product_to_dict(p) for p in recommended],
        "comparison": comparison,
        "trends": trends,
        "summary": summary,
    }


def _product_to_dict(p: Product) -> dict[str, Any]:
    """把 Product 转 dict,附加推荐字段。"""
    d = p.to_dict()
    extra = getattr(p, "__dict__", {})
    d["value_score"] = extra.get("value_score", 0.0)
    d["recommendations"] = extra.get("recommendations", [])
    return d
