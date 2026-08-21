"""拼多多采集器。

实现思路:
- 拼多多 PC 端无公开搜索页(只在 App / 小程序内),无开放 Web 入口。
- 本工具实现 mobile.yangkeduo.com 的搜索 HTML 解析(实测需要 anti_content 风控参数),
  无 anti_content 时会被风控拦,返回空 → 基类降级到 demo。
- 真实抓取拼多多需要 App 抓包或开放平台 API,本工具仅保留接口与解析结构。
"""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import quote_plus

from .base import BaseScraper, Product
from .http_util import http_get


class PDDScraper(BaseScraper):
    platform = "pdd"
    search_url = "https://mobile.yangkeduo.com/proxy/api/search?q={kw}&page=1&size=50"

    def _fetch(self, keyword: str, limit: int) -> list[Product]:
        url = self.search_url.format(kw=quote_plus(keyword))
        text = http_get(url, headers=self._headers(), timeout=self.timeout)
        # 拼多多此处通常返回 JSON,而非 HTML
        return self._parse_json(text, limit) or self._parse_html(text, limit)

    def _headers(self) -> dict[str, str]:
        return {
            "User-Agent": (
                "Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) "
                "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 Mobile/15E148 Safari/604.1"
            ),
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Referer": "https://mobile.yangkeduo.com/",
            # anti_content 是拼多多风控核心参数,缺省会被拦
            "anti-content": "0.0.0.0",
        }

    def _parse_json(self, text: str, limit: int) -> list[Product]:
        import json
        try:
            data = json.loads(text)
        except (json.JSONDecodeError, ValueError):
            return []
        items = data.get("data") or data.get("items") or data.get("goods_list") or []
        products: list[Product] = []
        for raw in items[:limit]:
            try:
                products.append(self._from_json_item(raw))
            except Exception:  # noqa: BLE001
                continue
        return products

    def _from_json_item(self, raw: dict) -> Product:
        sales_text = str(raw.get("sales_tip") or raw.get("salesTip") or "")
        return Product(
            platform=self.platform,
            title=str(raw.get("goods_name") or raw.get("goodsName") or ""),
            price=float(raw.get("normal_price") or raw.get("min_normal_price") or raw.get("price") or 0),
            original_price=float(raw.get("market_price") or raw.get("marketPrice") or 0),
            sales=self._parse_sales(sales_text),
            sales_text=sales_text,
            shop_name=str(raw.get("mall_name") or raw.get("mallName") or "拼多多商家"),
            shop_score=float(raw.get("mall_score") or 4.6),
            url=f"https://mobile.yangkeduo.com/goods.html?goods_id={raw.get('goods_id') or raw.get('goodsId')}",
            image_url=str(raw.get("thumb_url") or raw.get("hd_thumb_url") or ""),
            is_demo=False,
        )

    def _parse_html(self, html: str, limit: int) -> list[Product]:
        try:
            from bs4 import BeautifulSoup
        except ImportError as exc:
            raise RuntimeError("beautifulsoup4 not installed") from exc

        soup = BeautifulSoup(html, "lxml")
        items = soup.select("div.goods-item, div[class*='GoodsCard']")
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

        title_node = node.select_one(".goods-title, .title, [class*='title']")
        title = title_node.get_text(strip=True) if title_node else ""
        if not title:
            raise ValueError("no title")

        price = 0.0
        price_node = node.select_one(".price, [class*='Price']")
        if price_node:
            txt = price_node.get_text(strip=True)
            m = re.search(r"\d+(?:\.\d+)?", txt)
            if m:
                price = float(m.group())

        sales_text = ""
        sales_node = node.select_one(".sales, [class*='sales']")
        if sales_node:
            sales_text = sales_node.get_text(strip=True)

        sales = self._parse_sales(sales_text)
        return Product(
            platform=self.platform,
            title=title,
            price=price,
            original_price=price,
            sales=sales,
            sales_text=sales_text,
            shop_name="拼多多商家",
            shop_score=4.6,
            url="",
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
