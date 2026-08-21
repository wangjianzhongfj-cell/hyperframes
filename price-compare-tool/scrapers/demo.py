"""演示数据降级生成器。

真实抓取失败 / 命中风控 / 无网络时,根据关键词生成结构化、可分析的演示商品数据,
保证工具与演示网页始终可用。数据生成基于关键词哈希做确定性扰动,同一关键词两次运行结果接近。
"""

from __future__ import annotations

import hashlib
import random
import time
from dataclasses import replace

from .base import Product


# 平台 → 店铺名池(贴近真实命名风格,仅用于演示)
_SHOP_POOL = {
    "jd": [
        "京东自营官方旗舰店", "海尔京东自营店", "罗技京东自营官方旗舰店",
        "雷蛇京东自营旗舰店", "anker京东自营旗舰店", "小米京东自营旗舰店",
        "华为京东自营官方旗舰店", "ThinkPad京东自营旗舰店",
    ],
    "taobao": [
        "潮流数码专营店", "极客工坊", "外设之家",
        "数码驿站", "极客玩家数码店", "原厂正品数码",
        "潮流外设工厂店", "键鼠外设汇",
    ],
    "pdd": [
        "百亿补贴官方旗舰店", "拼工厂直供", "数码特卖场",
        "工厂源头好货", "拼多多官方补贴", "数码优惠汇",
        "百亿补贴数码店", "源头好货工厂店",
    ],
}

# 平台品牌调性 → 价格系数(用于让三个平台价格区间有差异)
_PRICE_FACTOR = {"jd": 1.05, "taobao": 1.0, "pdd": 0.78}


def _seed_from(keyword: str) -> int:
    """关键词 → 确定性随机种子,保证同一关键词结果可复现。"""
    return int(hashlib.md5(keyword.encode("utf-8")).hexdigest()[:8], 16)


def _sales_text(sales: int) -> str:
    """把整数销量渲染成中文文案(1.2万+ 风格)。"""
    if sales >= 10000:
        wan = sales / 10000
        if wan >= 10:
            return f"已售{int(wan)}万+"
        return f"已售{wan:.1f}万+"
    return f"已售{sales}件"


def _gen_title(keyword: str, rng: random.Random, idx: int) -> str:
    """生成贴近真实电商标题风格的演示商品标题。"""
    brands = ["罗技", "雷蛇", "雷柏", "ikbc", "akko", "杜伽", "黑峡谷", "海盗船",
              "anker", "小米", "华为", "漫步者", "联想", "华硕"]
    variants = ["机械键盘", "蓝牙耳机", "无线鼠标", "充电宝", "智能手表", "数据线"]
    features = ["RGB背光", "Type-C", "可热插拔", "87键", "104键", "客制化",
                "静音红轴", "茶轴", "青轴", "白光", "PBT键帽", "三模无线",
                "降噪", "长续航", "快充", "高清", "IPS", "高刷"]
    suffix = ["官方正品", "全国联保", "顺丰包邮", "七天无理由", "假一赔十", "现货速发"]

    brand = rng.choice(brands)
    feature1 = rng.choice(features)
    feature2 = rng.choice(features)
    variant = rng.choice(variants)
    sufx = rng.choice(suffix)
    # 把关键词融入标题(让演示数据与搜索词相关)
    main = keyword if keyword else variant
    return f"{brand} {main} {feature1} {feature2} {sufx}"


class DemoScraper:
    """演示数据生成器,被各平台采集器在真实抓取失败时调用。

    方法 search_for_platform(platform, keyword, limit) 返回对应平台的演示商品列表,
    内部用关键词哈希做种子,保证可复现、可分析。
    """

    def search_for_platform(self, platform: str, keyword: str, limit: int) -> list[Product]:
        if platform not in _SHOP_POOL:
            platform = "taobao"
        rng = random.Random(_seed_from(keyword) ^ hash(platform))
        factor = _PRICE_FACTOR.get(platform, 1.0)
        now = time.time()
        products: list[Product] = []

        # 基准价随关键词哈希波动,让不同关键词价区不同
        base_price = 30 + (rng.random() * 400)

        for idx in range(limit):
            # 价格围绕基准价扰动 + 平台系数
            price = round(max(9.9, base_price * factor * (0.4 + rng.random() * 1.6)), 2)
            # 原价(部分有折扣)
            has_discount = rng.random() < 0.5
            original_price = round(price * (1 + rng.uniform(0.05, 0.4)), 2) if has_discount else price
            # 销量
            sales = rng.choice([
                rng.randint(5, 200),
                rng.randint(500, 5000),
                rng.randint(8000, 50000),
                rng.randint(80000, 500000),
            ])
            shop_score = round(rng.uniform(4.3, 4.99), 2)
            coupon = round(rng.choice([0, 0, 0, 5, 10, 15, 20, 30, 50]), 2)

            product = Product(
                platform=platform,
                title=_gen_title(keyword, rng, idx),
                price=price,
                original_price=original_price,
                sales=sales,
                sales_text=_sales_text(sales),
                shop_name=rng.choice(_SHOP_POOL[platform]),
                shop_score=shop_score,
                url=self._gen_url(platform, idx, keyword),
                image_url="",
                coupon=coupon,
                fetched_at=now,
                is_demo=True,
            )
            products.append(product)

        return products

    @staticmethod
    def _gen_url(platform: str, idx: int, keyword: str) -> str:
        """生成贴近真实的演示 URL(仅占位,不可访问)。"""
        slug = hashlib.md5(f"{platform}-{idx}-{keyword}".encode()).hexdigest()[:10]
        if platform == "jd":
            return f"https://item.jd.com/{100000000 + idx * 137}.html"
        if platform == "taobao":
            return f"https://item.taobao.com/item.htm?id={600000000000 + idx * 99731}"
        if platform == "pdd":
            return f"https://mobile.yangkeduo.com/goods.html?goods_id={900000000000 + idx * 8761}"
        return f"https://example.com/{slug}"


# 便捷函数:生成一份完整的演示结果集(网页初始化示例用)
def generate_demo_dataset(keyword: str = "机械键盘", limit_per_platform: int = 8) -> list[Product]:
    """生成一份跨三平台的演示数据集,用于网页初始化示例。"""
    scraper = DemoScraper()
    out: list[Product] = []
    for platform in ("jd", "taobao", "pdd"):
        out.extend(scraper.search_for_platform(platform, keyword, limit_per_platform))
    return out


if __name__ == "__main__":
    # 直接运行 demo.py 可快速预览生成的数据
    # 用绝对导入路径运行:python -m scrapers.demo
    for p in generate_demo_dataset("机械键盘", 3):
        print(replace(p, title=p.title[:40]))
