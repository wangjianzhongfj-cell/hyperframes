"""平台采集器子包。

每个采集器实现 BaseScraper.search 接口,返回结构化商品列表。
真实抓取失败时由 demo.DemoScraper 提供降级数据。
"""

from .base import BaseScraper, Product, ScraperResult
from .demo import DemoScraper, generate_demo_dataset
from .jd import JDScraper
from .taobao import TaobaoScraper
from .pdd import PDDScraper

#: 平台标识 → 采集器类 的映射(供 pipeline 调度)
PLATFORM_SCRAPERS = {
    "jd": JDScraper,
    "taobao": TaobaoScraper,
    "pdd": PDDScraper,
}

__all__ = [
    "BaseScraper", "Product", "ScraperResult",
    "DemoScraper", "generate_demo_dataset",
    "JDScraper", "TaobaoScraper", "PDDScraper",
    "PLATFORM_SCRAPERS",
]
