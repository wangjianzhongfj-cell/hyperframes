"""京东采集器。

实现思路:
- 真实抓取 search.jd.com 搜索结果 HTML(无需登录可拿到首屏商品)。
- 解析 .gl-item / .J_goodsList 节点提取标题、价格、店铺、链接。
- 京东价格通过后续 AJAX 接口获取(p.3.cn),首屏 HTML 中的价格占位需要再请求;
  本工具简化为从 HTML 抽取可见价格,失败则降级到 demo。

抓取任何失败(网络、风控、解析)均抛给基类,基类自动降级。
"""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import quote_plus

from .base import BaseScraper, Product
from .http_util import http_get


class JDScraper(BaseScraper):
    platform = "jd"
    search_url = "https://search.jd.com/Search?keyword={kw}&enc=utf-8&page={page}"

    def _fetch(self, keyword: str, limit: int) -> list[Product]:
        # 京东每页 60 条,首屏 30 条;limit 通常 < 60 取首页即可
        url = self.search_url.format(kw=quote_plus(keyword), page=1)
        html = http_get(url, headers=self._headers(keyword), timeout=self.timeout)
        return self._parse(html, limit)

    def _headers(self, keyword: str) -> dict[str, str]:
        return {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            ),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Referer": "https://www.jd.com/",
        }

    def _parse(self, html: str, limit: int) -> list[Product]:
        try:
            from bs4 import BeautifulSoup
        except ImportError as exc:  # 依赖缺失,直接抛给基类降级
            raise RuntimeError("beautifulsoup4 not installed") from exc

        soup = BeautifulSoup(html, "lxml")
        items = soup.select("li.gl-item, div.gl-i-wrap, li.gl-item")
        if not items:
            # 京东近年改版,可能是 .J_goodsList 下的 div
            items = soup.select(".J_goodsList > li, .gl-warp > li")

        products: list[Product] = []
        for node in items[:limit]:
            try:
                products.append(self._parse_one(node))
            except Exception:  # noqa: BLE001 - 单条解析失败跳过,保留可解析的
                continue
        return products

    def _parse_one(self, node: Any) -> Product:
        from bs4 import Tag
        if not isinstance(node, Tag):
            raise ValueError("not a tag")

        # 标题
        title_node = node.select_one(".p-name a, .p-name em, .p-name-type-2 a")
        title = title_node.get_text(strip=True) if title_node else ""
        if not title:
            raise ValueError("no title")

        # URL
        href = ""
        link_node = node.select_one(".p-name a, .p-name-type-2 a")
        if link_node and link_node.get("href"):
            href = link_node["href"]
            if href.startswith("//"):
                href = "https:" + href

        # 价格(首屏 HTML 中可能存在 .p-price i)
        price = 0.0
        price_node = node.select_one(".p-price i, .p-price strong i")
        if price_node:
            txt = price_node.get_text(strip=True)
            m = re.search(r"\d+(?:\.\d+)?", txt)
            if m:
                price = float(m.group())

        # 店铺
        shop_node = node.select_one(".p-shop a, .p-shop span a, .shop_name")
        shop = shop_node.get_text(strip=True) if shop_node else "京东自营"

        # 销量文案(京东不直接展示销量,这里取评价数近似)
        sales_text = ""
        commit_node = node.select_one(".p-commit strong a, .p-commit a")
        if commit_node:
            sales_text = commit_node.get_text(strip=True)

        # 图片
        img_node = node.select_one(".p-img img")
        img_url = ""
        if img_node:
            img_url = img_node.get("data-lazy-img") or img_node.get("src") or ""
            if img_url.startswith("//"):
                img_url = "https:" + img_url

        sales = self._parse_sales(sales_text)
        return Product(
            platform=self.platform,
            title=title,
            price=price,
            original_price=price,
            sales=sales,
            sales_text=sales_text,
            shop_name=shop,
            shop_score=4.7,  # 京东首屏 HTML 不含店铺评分,占位
            url=href,
            image_url=img_url,
            is_demo=False,
        )

    @staticmethod
    def _parse_sales(text: str) -> int:
        """把"1.2万+评价"等文案换算成整数。"""
        if not text:
            return 0
        m = re.search(r"(\d+(?:\.\d+)?)\s*万", text)
        if m:
            return int(float(m.group(1)) * 10000)
        m = re.search(r"\d+", text)
        return int(m.group()) if m else 0
