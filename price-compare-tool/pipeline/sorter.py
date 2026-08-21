"""按价格升序排序。

主键价格(从低到高),同价时按销量(从高到低)作为次级排序。
返回新列表,不改原列表。
"""

from __future__ import annotations

from scrapers.base import Product


def sort_by_price(products: list[Product], ascending: bool = True) -> list[Product]:
    """按价格升序排序,价格相同按销量降序。

    Args:
        products:   待排序商品列表
        ascending:  True=价格升序(默认), False=价格降序

    Returns:
        新的已排序列表
    """
    return sorted(
        products,
        key=lambda p: (p.price if ascending else -p.price, -p.sales),
    )
