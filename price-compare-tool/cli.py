#!/usr/bin/env python3
"""电商商品价格自动化采集与对比 — 命令行工具。

用法示例:
    python cli.py --keyword "机械键盘" --limit 20
    python cli.py -k "蓝牙耳机" --platforms jd taobao --limit 15
    python cli.py -k "机械键盘" --format json csv html
    python cli.py -k "机械键盘" --demo            # 强制使用演示数据
    python cli.py --demo --keyword "充电宝"        # 不触发网络请求

输出落在 ./output/(可通过 --out 修改):
    result.json   — 完整结果 JSON
    result.csv   — 商品表 CSV
    report.html   — 自包含 HTML 报告
    chart_price.png, chart_trend.png — matplotlib 图表(matplotlib 可用时)
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from typing import Any

# 让脚本既能被当作模块导入(从项目根目录),也能直接 python cli.py 运行
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from pipeline import run, DEFAULT_PLATFORMS  # noqa: E402
from viz.report import render_html_report  # noqa: E402


PLATFORM_LABELS = {"jd": "京东", "taobao": "淘宝", "pdd": "拼多多"}


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="price-compare",
        description="电商商品价格自动化采集与对比 (京东 / 淘宝 / 拼多多)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="示例:\n  python cli.py -k 机械键盘 --limit 20\n  python cli.py -k 蓝牙耳机 --platforms jd taobao --demo",
    )
    p.add_argument("-k", "--keyword", required=True, help="搜索关键词(必填)")
    p.add_argument("--platforms", nargs="+", default=list(DEFAULT_PLATFORMS),
                   choices=["jd", "taobao", "pdd"],
                   help="参与的电商平台,默认三平台全部")
    p.add_argument("--limit", type=int, default=20, help="每个平台抓取上限,默认 20")
    p.add_argument("--format", nargs="+", default=["json", "csv", "html"],
                   choices=["json", "csv", "html", "png"],
                   help="输出格式,默认 json csv html")
    p.add_argument("--out", default="output", help="输出目录,默认 output/")
    p.add_argument("--demo", action="store_true",
                   help="强制使用演示数据(不发起真实网络请求)")
    p.add_argument("--no-charts", action="store_true",
                   help="跳过 matplotlib 图表生成(无 matplotlib 时自动跳过)")
    p.add_argument("--quiet", action="store_true", help="只输出最终结果路径")
    return p.parse_args()


def write_json(result: dict[str, Any], path: str) -> str:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    return path


def write_csv(result: dict[str, Any], path: str) -> str:
    products = result.get("products", [])
    fields = ["rank", "platform", "title", "price", "original_price",
              "sales", "sales_text", "shop_name", "shop_score",
              "value_score", "recommendations", "url"]
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(fields)
        for i, p in enumerate(products, 1):
            w.writerow([
                i, p["platform"], p["title"], p["price"], p["original_price"],
                p["sales"], p["sales_text"], p["shop_name"], p["shop_score"],
                p.get("value_score", 0), "|".join(p.get("recommendations", [])),
                p["url"],
            ])
    return path


def try_render_charts(result: dict[str, Any], out_dir: str, quiet: bool) -> dict[str, str] | None:
    """尝试生成 matplotlib PNG 图表;无 matplotlib 时返回 None。"""
    try:
        from viz.charts import render_charts
    except ImportError:
        if not quiet:
            print("[info] matplotlib 不可用,跳过 PNG 图表(HTML 报告仍含内嵌 SVG)", file=sys.stderr)
        return None
    try:
        return render_charts(result, out_dir)
    except Exception as exc:  # noqa: BLE001
        if not quiet:
            print(f"[warn] 图表生成失败: {exc}(HTML 报告仍含内嵌 SVG)", file=sys.stderr)
        return None


def print_summary(result: dict[str, Any]) -> None:
    s = result["summary"]
    print()
    print("=" * 64)
    print(f"  关键词: {result['keyword']}")
    print(f"  商品数: {s['total_products']}  (真实 {s['real_count']} / 演示 {s['demo_count']})")
    print(f"  价格区间: ¥{s['min_price']:.2f}  ~  ¥{s['max_price']:.2f}")
    print(f"  中位价: ¥{result['trends']['overall_median']:.2f}   均价: ¥{result['trends']['overall_avg']:.2f}")
    print(f"  耗时: {s['elapsed_seconds']}s")
    print("-" * 64)
    print(f"  {'平台':<10} {'数':>3}  {'最低':>8}  {'均价':>8}  {'最高':>8}  {'总销':>10}  {'店分':>5}")
    for st in result["comparison"]["stats"]:
        print(f"  {PLATFORM_LABELS.get(st['platform'], st['platform']):<8} {st['count']:>3}  "
              f"¥{st['min_price']:>7.2f}  ¥{st['avg_price']:>7.2f}  ¥{st['max_price']:>7.2f}  "
              f"{st['total_sales']:>10,}  {st['avg_shop_score']:>5.2f}")
    print("-" * 64)
    print("  Top 5 性价比推荐:")
    for p in result["products"][:5]:
        tags = ", ".join(p["recommendations"]) or "-"
        print(f"    #{result['products'].index(p)+1:<2} {p['platform']:<7} ¥{p['price']:>7.2f}  "
              f"score={p['value_score']:.3f}  {p['title'][:32]:<32}  [{tags}]")
    print("=" * 64)


def main() -> int:
    args = parse_args()
    os.makedirs(args.out, exist_ok=True)

    if not args.quiet:
        print(f"[info] 关键词='{args.keyword}' 平台={args.platforms} limit={args.limit} "
              f"demo={args.demo}", file=sys.stderr)

    result = run(
        keyword=args.keyword,
        platforms=args.platforms,
        limit=args.limit,
        demo_only=args.demo,
    )

    outputs: list[str] = []

    if "json" in args.format or "html" in args.format:
        # 总是需要 result.json 作为完整结果(HTML 报告引用其中数据)
        outputs.append(write_json(result, os.path.join(args.out, "result.json")))
    if "csv" in args.format:
        outputs.append(write_csv(result, os.path.join(args.out, "result.csv")))

    chart_paths = None
    if "png" in args.format or "html" in args.format:
        if not args.no_charts:
            chart_paths = try_render_charts(result, args.out, args.quiet)

    if "html" in args.format:
        outputs.append(render_html_report(
            result,
            os.path.join(args.out, "report.html"),
            chart_paths=chart_paths,
        ))

    if not args.quiet:
        print_summary(result)
        print()
        print("输出文件:")
        for p in outputs:
            print(f"  - {os.path.abspath(p)}")
    else:
        for p in outputs:
            print(os.path.abspath(p))

    return 0


if __name__ == "__main__":
    sys.exit(main())
