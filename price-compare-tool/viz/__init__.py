"""可视化子包。

    charts — matplotlib 离线图表(价格分布 / 平台对比 / 趋势)
    report — 自包含 HTML 报告(内嵌 SVG,无外部依赖)

charts 模块依赖 matplotlib,懒加载以避免无 matplotlib 环境下整个 viz 包不可用。
"""

# 懒加载 render_charts:无 matplotlib 时调用会抛出友好错误
def render_charts(*args, **kwargs):
    try:
        from .charts import render_charts as _impl
    except ImportError as exc:
        raise ImportError(
            "render_charts 需要 matplotlib,请 pip install matplotlib,或使用 --no-charts 跳过 PNG 图表"
        ) from exc
    return _impl(*args, **kwargs)


from .constants import PLATFORM_COLORS, PLATFORM_LABELS
from .report import render_html_report

__all__ = ["render_charts", "render_html_report", "PLATFORM_COLORS", "PLATFORM_LABELS"]
