"""可视化常量(平台颜色与标签)。

独立模块,charts.py / report.py / 前端都引用,不依赖 matplotlib。
"""

PLATFORM_COLORS = {
    "jd": "#e1251b",      # 京东红
    "taobao": "#ff7400",  # 淘宝橙
    "pdd": "#e02e24",     # 拼多多红(略偏粉调区别于京东)
}

PLATFORM_LABELS = {
    "jd": "JD.com",
    "taobao": "Taobao",
    "pdd": "Pinduoduo",
}
