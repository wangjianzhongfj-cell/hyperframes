"""HTTP 工具模块。

集中管理 requests 会话、超时、代理、重试,所有采集器共用。
沙箱环境自动透传 HTTP_PROXY / HTTPS_PROXY 环境变量(标准库默认行为,这里只显式记录)。
"""

from __future__ import annotations

import os
import socket
from typing import Any


def _is_offline() -> bool:
    """检测是否在无网环境(避免长时间等待)。

    探测一个稳定的 DNS;失败则视为离线,采集器直接抛异常走降级。
    """
    try:
        socket.gethostbyname("www.baidu.com")
        return False
    except OSError:
        return True


def http_get(url: str, headers: dict[str, str] | None = None,
             timeout: float = 8.0, params: dict | None = None) -> str:
    """发起 GET 请求返回文本。

    Args:
        url:     请求 URL
        headers: 请求头
        timeout: 超时秒
        params:  查询参数

    Returns:
        响应文本

    Raises:
        RuntimeError: 依赖缺失 / 离线环境
        requests.RequestException: 网络异常(由基类捕获降级)
    """
    if _is_offline():
        raise RuntimeError("sandbox offline: no network egress")

    try:
        import requests
    except ImportError as exc:
        raise RuntimeError("requests not installed") from exc

    proxies = None
    # 沙箱可能配置 HTTP_PROXY / HTTPS_PROXY;requests 默认会读取,这里显式拼装以便调试
    if os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy"):
        proxies = {
            "http": os.environ.get("HTTP_PROXY") or os.environ.get("http_proxy"),
            "https": os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy"),
        }

    resp = requests.get(url, headers=headers, params=params, timeout=timeout,
                        proxies=proxies, allow_redirects=True)
    resp.raise_for_status()
    # 京东 / 淘宝返回 gb2312/gbk 的情况
    if resp.encoding and resp.encoding.lower() in ("iso-8859-1",):
        resp.encoding = resp.apparent_encoding or "utf-8"
    return resp.text


def http_get_json(url: str, headers: dict[str, str] | None = None,
                  timeout: float = 8.0, params: dict | None = None) -> Any:
    """GET 请求并返回 JSON 对象。"""
    import json
    text = http_get(url, headers=headers, timeout=timeout, params=params)
    return json.loads(text)
