# 电商商品价格自动化采集与对比工具

从京东 / 淘宝 / 淘宝 / 拼多多批量抓取商品价格、销量、店铺评分等关键信息,自动清洗去重、按价格排序,生成横向对比、价格趋势图表与性价比推荐。

提供两个入口:

- **命令行工具 `cli.py`** — 单次关键词搜索,输出 CSV / JSON / HTML 报告(含图表)。
- **演示网页 `server.py` + `web/`** — 浏览器输入关键词后现场调用脚本,实时渲染对比结果;首次打开即附带示例数据与对应结果。

---

## 整体架构

```
┌──────────────────────────────────────────────────────────────────┐
│                       用户入口层                                  │
│  cli.py (CLI)            server.py (FastAPI)                    │
│                              │                                   │
│                              ▼                                   │
│                      pipeline.run(keyword)                      │
└──────────────────────────────┬───────────────────────────────────┘
                               │
        ┌──────────────────────┼──────────────────────┐
        ▼                      ▼                      ▼
   scrapers.jd           scrapers.taobao        scrapers.pdd
   (HTTP + BS4)          (HTTP + BS4)           (HTTP + BS4)
        │                      │                      │
        └──────────┬───────────┴──────────────────────┘
                   │ 抓取失败 / 风控触发
                   ▼
            scrapers.demo  (演示数据降级,保证工具始终可用)
                   │
                   ▼
        ┌──────────────────────────────────────┐
        │  pipeline 数据处理管道                │
        │  cleaner  → sorter  → comparator     │
        │            → trends → recommender    │
        └──────────────────┬───────────────────┘
                           │
              ┌────────────┴────────────┐
              ▼                         ▼
       viz.charts              viz.report
       (matplotlib)            (HTML + 内嵌 SVG)
              │                         │
              ▼                         ▼
       output/*.png             output/report.html
                                  + result.json
```

### 关键设计

1. **统一抓取接口** — 所有平台 scraper 继承 `BaseScraper`,实现 `search(keyword, limit) -> List[Product]`。返回结构化商品对象,下游无需关心来源差异。
2. **真实抓取 + 演示降级** — 优先尝试真实 HTTP 抓取(带浏览器 UA、Referer、超时控制);抓取失败、命中风控、无网络时自动降级到 `scrapers.demo`,生成与关键词相关的真实感演示数据,工具始终可用。
3. **管道式数据处理** — `cleaner → sorter → comparator → trends → recommender` 五段串联,每段纯函数,易测试、易扩展。
4. **性价比推荐算法** — 综合价格(越低越好)、销量(越高越好)、店铺评分(越高越好)三项做 min-max 归一化加权得分。
5. **可视化双轨** — CLI 离线生成 matplotlib 图表与自包含 HTML 报告;网页端用 Chart.js 实时渲染。

---

## 安装

```bash
cd price-compare-tool
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

## 命令行用法

```bash
# 抓取"机械键盘",三平台各取 20 条,输出到 output/
python cli.py --keyword "机械键盘" --limit 20

# 仅抓京东、淘宝
python cli.py --keyword "蓝牙耳机" --platforms jd taobao --limit 15

# 输出 JSON / CSV / HTML 报告
python cli.py --keyword "机械键盘" --format json csv html

# 强制使用演示数据(不触发真实网络请求)
python cli.py --keyword "机械键盘" --demo
```

输出文件落在 `output/` 目录:`result.json`、`result.csv`、`report.html`、`chart_price.png`、`chart_trend.png`。

## 启动演示网页

```bash
python server.py
# 浏览器打开 http://127.0.0.1:8000
```

网页打开即展示一份示例数据(关键词"机械键盘")与对应的分析结果。在搜索框输入新关键词回车,后端现场调用 `pipeline.run`,实时渲染对比表与图表。

---

## 合规说明

京东、淘宝、拼多多均对未授权爬取有反爬与 ToS 限制。本工具的真实抓取逻辑仅用于学习架构与协议分析;**默认在抓取失败时降级到演示数据**,不会高频请求真实站点。生产环境使用请:
- 取得平台开放平台 API 授权(京东宙斯、淘宝开放平台、拼多多开放平台)。
- 或登录态 Cookie + 合理 QPS + 数据缓存,遵循 robots.txt 与平台 ToS。

本仓库不内置任何登录凭据。
