"""数据处理管道子包。

五段串联,每段纯函数:
    cleaner     — 清洗空值 / 规范字段 / 去重
    sorter      — 按价格升序排序
    comparator  — 跨平台横向对比统计
    trends      — 价格分布与区间趋势
    recommender — 性价比推荐标注

入口函数:
    run(keyword, platforms, limit, demo_only) — 完整流程编排
"""

from .cleaner import clean_and_dedup
from .sorter import sort_by_price
from .comparator import build_comparison
from .trends import build_trends
from .recommender import annotate_recommendations
from .runner import run, DEFAULT_PLATFORMS

__all__ = [
    "clean_and_dedup",
    "sort_by_price",
    "build_comparison",
    "build_trends",
    "annotate_recommendations",
    "run",
    "DEFAULT_PLATFORMS",
]
