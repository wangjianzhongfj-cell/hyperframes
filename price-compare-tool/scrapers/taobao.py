"""淘宝采集器。

实现思路:
- 淘宝 PC 端搜索(s.taobao.com)需登录 Cookie,无 Cookie 直接访问会跳登录页。
- 本工具仍实现完整 HTML 解析逻辑(SS.common-select 等节点);
  无 Cookie 时 http_get 会得到登录跳转 HTML,解析为空,基类自动降级到 demo。
- 真实环境使用请在请求头里塞登录 Cookie(headers 模块支持环境变量 TAOMALL_COOKIE)。
"""

from __future__ import annotations

import os
import re
from typing import Any
from urllib.parse import quote_plus

from .base import BaseScraper, Product
from .http_util import http_get


class TaobaoScraper(BaseScraper):
    platform = "taobao"
    search_url = "https://s.taobao.com/search?q={kw}&imgfile=&js=1&stats_click=search_radio_all"

    def _fetch(self, keyword: str, limit: int) -> list[Product]:
        url = self.search_url.format(kw=quote_plus(keyword))
        html = http_get(url, headers=self._headers(), timeout=self.timeout)
        return self._parse(html, limit)

    def _headers(self) -> dict[str, str]:
        cookie = os.environ.get("TAOBAO_COOKIE", "")
        h = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            ),
            "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Referer": "https://www.taobao.com/",
        }
        if cookie:
            h["Cookie"] = cookie
        return h

    def _parse(self, html: str, limit: int) -> list[Product]:
        try:
            from bs4 import BeautifulSoup
        except ImportError as exc:
            raise RuntimeError("beautifulsoup4 not installed") from exc

        soup = BeautifulSoup(html, "lxml")
        # 淘宝搜索结果页新版节点
        items = soup.select("div.Card--doubleCardWrapper, div[class*='ContentItem']")
        if not items:
            items = soup.select("div[class*='doubleCardWrapper']")

        products: list[Product] = []
        for node in items[:limit]:
            try:
                products.append(self._parse_one(node))
            except Exception:  # noqa: BLE001
                continue
        return products

    def _parse_one(self, node: Any) -> Product:
        from bs4 import Tag
        if not isinstance(node, Tag):
            raise ValueError("not a tag")

        # 标题
        title_node = node.select_one("a[class*='Title'], span[class*='titleText']")
        title = title_node.get_text(strip=True) if title_node else ""
        if not title:
            raise ValueError("no title")

        # 价格
        price = 0.0
        price_node = node.select_one("span[class*='priceInt'], div[class*='Price'], .price")
        if price_node:
            txt = price_node.get_text(strip=True)
            m = re.search(r"\d+(?:\.\d+)?", txt)
            if m:
                price = float(m.group())

        # 销量
        sales_text = ""
        sales_node = node.select_one("span[class*='realSales'], span[class*='sold']")
        if sales_node:
            sales_text = sales_node.get_text(strip=True)

        # 店铺
        shop_node = node.select_one("a[class*='shopNameText'], span[class*='shopName']")
        shop = shop_node.get_text(strip=True) if shop_node else ""

        # 链接
        href = ""
        link_node = node.select_one("a[href*='item.taobao'], a[href*='detail.tmall']")
        if link_node and link_node.get("href"):
            href = link_node["href"]
            if href.startswith("//"):
                href = "https:" + href

        sales = self._parse_sales(sales_text)
        return Product(
            platform=self.platform,
            title=title,
            price=price,
            original_price=price,
            sales=sales,
            sales_text=sales_text,
            shop_name=shop,
            shop_score=4.8,  # 淘宝首屏 HTML 不含评分,占位
            url=href,
            is_demo=False,
        )

    @staticmethod
    def _parse_sales(text: str) -> int:
        if not text:
            return 0
        m = re.search(r"(\d+(?:\.\d+)?)\s*万", text)
        if m:
            return int(float(m.group(1)) * 10000)
        m = re.search(r"\d+", text)
        return int(m.group()) if m else 0
