"""自包含 HTML 报告生成器。

输出单文件 report.html,所有图表以 SVG 内嵌,无外部依赖,可邮件分享。
"""

from __future__ import annotations

import base64
import os
from typing import Any

from .constants import PLATFORM_COLORS, PLATFORM_LABELS


def _svg_bar_chart(stats: list[dict[str, Any]], keyword: str) -> str:
    """生成 SVG 平台价格对比柱状图(纯字符串,无依赖)。"""
    if not stats:
        return '<div class="empty">No data</div>'
    width, height = 720, 320
    pad_l, pad_b, pad_t = 60, 50, 30
    plot_w = width - pad_l - 20
    plot_h = height - pad_b - pad_t
    max_val = max(s["max_price"] for s in stats) or 1.0
    n = len(stats)
    group_w = plot_w / n
    bar_w = group_w * 0.22

    parts = [f'<svg viewBox="0 0 {width} {height}" class="chart">']
    parts.append(f'<text x="{width/2}" y="18" text-anchor="middle" class="title">Price Comparison — {keyword}</text>')

    # Y 轴网格 + 刻度
    for i in range(5):
        v = max_val * (1 - i / 4)
        y = pad_t + plot_h * i / 4
        parts.append(f'<line x1="{pad_l}" y1="{y}" x2="{width-20}" y2="{y}" stroke="#eee" />')
        parts.append(f'<text x="{pad_l-6}" y="{y+3}" text-anchor="end" class="axis">¥{v:.0f}</text>')

    # 柱
    for i, s in enumerate(stats):
        x0 = pad_l + i * group_w + (group_w - bar_w * 3) / 2
        color = PLATFORM_COLORS.get(s["platform"], "#888")
        label = PLATFORM_LABELS.get(s["platform"], s["platform"])
        for j, (key, val) in enumerate([("min", s["min_price"]), ("avg", s["avg_price"]), ("max", s["max_price"])]):
            h = (val / max_val) * plot_h
            x = x0 + j * bar_w
            y = pad_t + plot_h - h
            alpha = 0.55 + j * 0.2
            parts.append(f'<rect x="{x}" y="{y}" width="{bar_w-1}" height="{h}" fill="{color}" fill-opacity="{alpha}" />')
            parts.append(f'<text x="{x + bar_w/2}" y="{y-3}" text-anchor="middle" class="bar-label">¥{val:.0f}</text>')
        # 平台标签
        parts.append(f'<text x="{x0 + bar_w*1.5}" y="{pad_t + plot_h + 18}" text-anchor="middle" class="axis">{label}</text>')

    # 图例
    for j, key in enumerate(["Min", "Avg", "Max"]):
        x = width - 110
        y = pad_t + j * 14
        parts.append(f'<rect x="{x}" y="{y-8}" width="10" height="8" fill="#666" fill-opacity="{0.55 + j*0.2}" />')
        parts.append(f'<text x="{x+14}" y="{y}" class="axis">{key}</text>')

    parts.append('</svg>')
    return "".join(parts)


def _svg_trend_chart(trends: dict[str, Any], keyword: str) -> str:
    """生成 SVG 价格分布直方图(堆叠分平台)。"""
    bins = trends.get("bins", [])
    if not bins:
        return '<div class="empty">No data</div>'
    width, height = 760, 340
    pad_l, pad_b, pad_t = 60, 70, 30
    plot_w = width - pad_l - 20
    plot_h = height - pad_b - pad_t
    n = len(bins)
    bar_w = plot_w / n * 0.85
    platforms_order = ["jd", "taobao", "pdd"]
    max_count = max((sum(b["platforms"].values()) for b in bins), default=1) or 1

    parts = [f'<svg viewBox="0 0 {width} {height}" class="chart">']
    parts.append(f'<text x="{width/2}" y="18" text-anchor="middle" class="title">Price Distribution — {keyword}</text>')

    # Y 轴
    for i in range(5):
        v = max_count * (1 - i / 4)
        y = pad_t + plot_h * i / 4
        parts.append(f'<line x1="{pad_l}" y1="{y}" x2="{width-20}" y2="{y}" stroke="#eee" />')
        parts.append(f'<text x="{pad_l-6}" y="{y+3}" text-anchor="end" class="axis">{v:.0f}</text>')

    # 柱
    for i, b in enumerate(bins):
        x = pad_l + i * (plot_w / n) + (plot_w / n - bar_w) / 2
        bottom_y = pad_t + plot_h
        for pf in platforms_order:
            cnt = b["platforms"].get(pf, 0)
            if cnt == 0:
                continue
            h = (cnt / max_count) * plot_h
            y = bottom_y - h
            color = PLATFORM_COLORS.get(pf, "#888")
            parts.append(f'<rect x="{x}" y="{y}" width="{bar_w}" height="{h}" fill="{color}" fill-opacity="0.85" />')
            bottom_y = y
        # 区间标签
        parts.append(f'<text x="{x + bar_w/2}" y="{pad_t + plot_h + 14}" text-anchor="middle" class="axis" transform="rotate(-25 {x + bar_w/2},{pad_t + plot_h + 14})">¥{b["range"][0]:.0f}+</text>')

    # 图例
    for i, pf in enumerate(platforms_order):
        x = width - 110
        y = pad_t + i * 14
        parts.append(f'<rect x="{x}" y="{y-8}" width="10" height="8" fill="{PLATFORM_COLORS.get(pf, "#888")}" fill-opacity="0.85" />')
        parts.append(f'<text x="{x+14}" y="{y}" class="axis">{PLATFORM_LABELS.get(pf, pf)}</text>')

    parts.append('</svg>')
    return "".join(parts)


_TAG_LABELS = {
    "best_value": "🏆 性价比最佳",
    "good_value": "✓ 性价比优",
    "low_price": "¥ 低价段",
    "hot_pick": "🔥 热销",
}


def render_html_report(result: dict[str, Any], out_path: str, chart_paths: dict[str, str] | None = None) -> str:
    """生成自包含 HTML 报告。

    Args:
        result:      pipeline.run 输出
        out_path:    输出 html 路径
        chart_paths: 可选,matplotlib PNG 路径(嵌入 base64);None 时用内嵌 SVG

    Returns:
        实际写入路径
    """
    keyword = result.get("keyword", "")
    summary = result.get("summary", {})
    sources = result.get("sources", [])
    products = result.get("products", [])
    comparison = result.get("comparison", {})
    trends = result.get("trends", {})

    # 优先用内嵌 SVG(matplotlib 不可用时也能渲染)
    price_svg = _svg_bar_chart(comparison.get("stats", []), keyword)
    trend_svg = _svg_trend_chart(trends, keyword)

    # 如果有 PNG 图,以 base64 嵌入
    chart_imgs = ""
    if chart_paths:
        for name, path in chart_paths.items():
            if os.path.exists(path):
                with open(path, "rb") as f:
                    b64 = base64.b64encode(f.read()).decode()
                chart_imgs += f'<img src="data:image/png;base64,{b64}" alt="{name}" />'

    # 来源徽标
    source_badges = " ".join(
        f'<span class="badge badge-{s["platform"]} {"badge-demo" if s["demo"] else "badge-real"}">{PLATFORM_LABELS.get(s["platform"], s["platform"])} {"demo" if s["demo"] else "live"}</span>'
        for s in sources
    )

    # 商品表
    rows = []
    for i, p in enumerate(products, 1):
        tags_html = "".join(
            f'<span class="tag tag-{t}">{_TAG_LABELS.get(t, t)}</span>'
            for t in p.get("recommendations", [])
        )
        discount = ""
        if p["original_price"] > p["price"]:
            discount = f'<span class="discount">¥{p["original_price"]:.2f}</span>'
        rows.append(f"""
        <tr class="platform-{p["platform"]}">
          <td class="rank">{i}</td>
          <td><span class="badge badge-{p["platform"]}">{PLATFORM_LABELS.get(p["platform"], p["platform"])}</span></td>
          <td class="title"><a href="{p["url"]}" target="_blank" rel="noopener">{p["title"]}</a></td>
          <td class="price">¥{p["price"]:.2f} {discount}</td>
          <td>{p["sales_text"] or p["sales"]}</td>
          <td>{p["shop_name"]}</td>
          <td>{p["shop_score"]:.2f}</td>
          <td class="score">{p["value_score"]:.3f}</td>
          <td class="tags">{tags_html}</td>
        </tr>""")

    # 平台对比表
    stat_rows = []
    for s in comparison.get("stats", []):
        stat_rows.append(f"""
        <tr>
          <td><span class="badge badge-{s["platform"]}">{PLATFORM_LABELS.get(s["platform"], s["platform"])}</span></td>
          <td>{s["count"]}</td>
          <td>¥{s["min_price"]:.2f}</td>
          <td>¥{s["avg_price"]:.2f}</td>
          <td>¥{s["median_price"]:.2f}</td>
          <td>¥{s["max_price"]:.2f}</td>
          <td>{s["total_sales"]:,}</td>
          <td>{s["avg_shop_score"]:.2f}</td>
        </tr>""")

    html = f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<title>价格对比报告 — {keyword}</title>
<style>
  :root {{
    --jd: #e1251b; --taobao: #ff7400; --pdd: #e02e24;
  }}
  * {{ box-sizing: border-box; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
         margin: 0; padding: 32px; background: #f7f7f9; color: #222; }}
  .container {{ max-width: 1180px; margin: 0 auto; }}
  h1 {{ font-size: 24px; margin: 0 0 4px; }}
  .sub {{ color: #666; margin: 0 0 20px; font-size: 13px; }}
  .sources {{ margin-bottom: 20px; }}
  .badge {{ display: inline-block; padding: 2px 8px; border-radius: 10px; font-size: 11px;
            font-weight: 600; color: #fff; background: #999; }}
  .badge-jd {{ background: var(--jd); }}
  .badge-taobao {{ background: var(--taobao); }}
  .badge-pdd {{ background: var(--pdd); }}
  .badge-real {{ box-shadow: 0 0 0 2px #2ecc71 inset; }}
  .badge-demo {{ box-shadow: 0 0 0 2px #f39c12 inset; }}
  .summary {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin: 20px 0; }}
  .card {{ background: #fff; padding: 14px 16px; border-radius: 8px; box-shadow: 0 1px 3px rgba(0,0,0,0.06); }}
  .card .num {{ font-size: 22px; font-weight: 700; color: #222; }}
  .card .label {{ font-size: 12px; color: #888; margin-top: 4px; }}
  .charts {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin: 20px 0; }}
  .charts .chart-card {{ background: #fff; padding: 16px; border-radius: 8px; box-shadow: 0 1px 3px rgba(0,0,0,0.06); }}
  .chart {{ width: 100%; height: auto; }}
  .chart .title {{ font-size: 13px; fill: #444; font-weight: 600; }}
  .chart .axis {{ font-size: 10px; fill: #888; }}
  .chart .bar-label {{ font-size: 9px; fill: #666; }}
  table {{ width: 100%; border-collapse: collapse; background: #fff;
          border-radius: 8px; overflow: hidden; box-shadow: 0 1px 3px rgba(0,0,0,0.06); }}
  th, td {{ padding: 9px 10px; text-align: left; border-bottom: 1px solid #eee; font-size: 13px; }}
  th {{ background: #fafafa; color: #555; font-weight: 600; font-size: 12px; text-transform: uppercase; }}
  tr:hover {{ background: #fafafa; }}
  td.rank {{ text-align: center; color: #888; font-weight: 600; }}
  td.title {{ max-width: 320px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
  td.title a {{ color: #1a73e8; text-decoration: none; }}
  td.title a:hover {{ text-decoration: underline; }}
  td.price {{ font-weight: 700; color: var(--jd); white-space: nowrap; }}
  .discount {{ text-decoration: line-through; color: #aaa; font-weight: 400; font-size: 11px; margin-left: 6px; }}
  td.score {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; color: #2c3e50; }}
  .tag {{ display: inline-block; padding: 1px 6px; margin-right: 3px; border-radius: 4px;
          font-size: 10px; font-weight: 600; }}
  .tag-best_value {{ background: #fef3c7; color: #92400e; }}
  .tag-good_value {{ background: #dcfce7; color: #166534; }}
  .tag-low_price {{ background: #dbeafe; color: #1e40af; }}
  .tag-hot_pick {{ background: #fee2e2; color: #991b1b; }}
  .section-title {{ margin: 32px 0 12px; font-size: 16px; font-weight: 700;
                    border-left: 4px solid var(--jd); padding-left: 10px; }}
  footer {{ margin-top: 40px; padding-top: 16px; border-top: 1px solid #eee; color: #999; font-size: 11px; }}
  img {{ max-width: 100%; }}
</style>
</head>
<body>
<div class="container">
  <h1>价格对比报告</h1>
  <p class="sub">关键词: <b>{keyword}</b> · 生成于 {summary.get('generated_at', '')} · 耗时 {summary.get('elapsed_seconds', 0)}s</p>
  <div class="sources">{source_badges}</div>

  <div class="summary">
    <div class="card"><div class="num">{summary.get('total_products', 0)}</div><div class="label">商品总数</div></div>
    <div class="card"><div class="num">¥{summary.get('min_price', 0):.2f}</div><div class="label">最低价</div></div>
    <div class="card"><div class="num">¥{summary.get('max_price', 0):.2f}</div><div class="label">最高价</div></div>
    <div class="card"><div class="num">¥{trends.get('overall_median', 0):.2f}</div><div class="label">价格中位数</div></div>
  </div>

  <div class="section-title">价格可视化</div>
  <div class="charts">
    <div class="chart-card">{price_svg}</div>
    <div class="chart-card">{trend_svg}</div>
  </div>
  {chart_imgs}

  <div class="section-title">平台横向对比</div>
  <table>
    <thead><tr><th>平台</th><th>商品数</th><th>最低价</th><th>平均价</th><th>中位价</th><th>最高价</th><th>总销量</th><th>店铺均分</th></tr></thead>
    <tbody>{"".join(stat_rows)}</tbody>
  </table>

  <div class="section-title">商品详情(按价格升序)</div>
  <table>
    <thead><tr><th>#</th><th>平台</th><th>标题</th><th>价格</th><th>销量</th><th>店铺</th><th>评分</th><th>性价比</th><th>推荐</th></tr></thead>
    <tbody>{"".join(rows)}</tbody>
  </table>

  <footer>
    生成方式:{"演示数据" if summary.get("all_demo") else "真实抓取+演示混合"} ·
    工具版本 1.0.0 · 报告自包含,可离线分享
  </footer>
</div>
</body>
</html>"""

    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)
    return out_path
