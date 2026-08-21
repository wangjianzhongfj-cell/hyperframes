"""采集器基类与数据模型。

定义所有平台采集器必须实现的统一接口,以及下游管道消费的商品数据结构。
"""

from __future__ import annotations

import time
import uuid
from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class Product:
    """标准化商品数据结构。

    所有平台采集器最终输出此结构,下游管道不关心来源差异。

    Attributes:
        product_id:        工具内部稳定 ID(去重键),默认随机生成
        platform:          平台标识 jd / taobao / pdd
        title:             商品标题
        price:             价格(元,浮点)
        original_price:    原价(用于折扣展示),缺省等于 price
        sales:             销量(整数件数;采集时若是"万+"会换算)
        sales_text:        销量原始文案(如 "已售1.2万+")
        shop_name:         店铺名称
        shop_score:        店铺评分(0-5 分)
        url:               商品详情页 URL
        image_url:         主图 URL
        coupon:            优惠券金额(元),无则 0
        fetched_at:        采集时间戳(秒)
        is_demo:           是否来自演示降级数据
    """

    product_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    platform: str = ""
    title: str = ""
    price: float = 0.0
    original_price: float = 0.0
    sales: int = 0
    sales_text: str = ""
    shop_name: str = ""
    shop_score: float = 0.0
    url: str = ""
    image_url: str = ""
    coupon: float = 0.0
    fetched_at: float = field(default_factory=time.time)
    is_demo: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ScraperResult:
    """单次采集结果,包含商品列表与采集元信息。

    Attributes:
        platform:    平台标识
        keyword:     搜索关键词
        products:    抓到的商品列表
        ok:          是否真实抓取成功(未走降级)
        demo:        是否走了演示数据降级
        error:       失败原因(ok=False 时填写)
        elapsed:     采集耗时(秒)
    """

    platform: str
    keyword: str
    products: list[Product] = field(default_factory=list)
    ok: bool = False
    demo: bool = False
    error: str = ""
    elapsed: float = 0.0


class BaseScraper:
    """平台采集器基类。

    子类必须实现 `_fetch(keyword, limit)` 返回 `list[Product]`。
    基类负责:重试、降级到 DemoScraper、封装 ScraperResult。
    """

    #: 平台标识,子类覆盖
    platform: str = "base"

    #: 搜索 URL 模板,子类覆盖
    search_url: str = ""

    def __init__(self, timeout: float = 8.0, max_retries: int = 1, allow_demo: bool = True):
        self.timeout = timeout
        self.max_retries = max_retries
        self.allow_demo = allow_demo
        # 延迟导入避免循环依赖
        from .demo import DemoScraper
        self._demo = DemoScraper()

    def search(self, keyword: str, limit: int = 20) -> ScraperResult:
        """搜索关键词并返回结构化结果。

        Args:
            keyword: 搜索关键词
            limit:   每个平台最多返回的商品数

        Returns:
            ScraperResult:含商品列表与采集状态
        """
        import time as _time
        start = _time.time()
        products: list[Product] = []
        error = ""
        ok = False
        demo = False

        for attempt in range(self.max_retries + 1):
            try:
                products = self._fetch(keyword, limit)
                if products:
                    ok = True
                    break
            except Exception as exc:  # noqa: BLE001 - 采集器需要吞掉所有异常以降级
                error = f"{type(exc).__name__}: {exc}"

        if not products and self.allow_demo:
            # 真实抓取失败或返回空 → 降级演示数据
            products = self._demo.search_for_platform(self.platform, keyword, limit)
            demo = True
            ok = False
            if not error:
                error = "real fetch returned empty, fell back to demo data"

        # 截断到 limit
        products = products[:limit]
        return ScraperResult(
            platform=self.platform,
            keyword=keyword,
            products=products,
            ok=ok,
            demo=demo,
            error=error,
            elapsed=round(_time.time() - start, 3),
        )

    # -- 子类实现 -------------------------------------------------------
    def _fetch(self, keyword: str, limit: int) -> list[Product]:
        """实际抓取逻辑,子类实现。

        Raises:
            NotImplementedError: 基类未实现
        """
        raise NotImplementedError
