"""电商价格采集对比 — 演示网页后端。

提供两个 API:
    GET  /api/sample         — 返回初始化示例数据(examples/sample_data.json)
    POST /api/search         — 现场调用 pipeline.run 跑一遍,返回完整结果
    GET  /api/health         — 健康检查

并把 web/ 目录作为静态资源挂载到根路径,打开 / 即看到演示页。

启动:
    python server.py
    # 浏览器打开 http://127.0.0.1:8000
"""

from __future__ import annotations

import json
import os
import sys
import time
from typing import Any

# 让 server.py 既能直接运行,也能被 import
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fastapi import FastAPI, HTTPException  # noqa: E402
from fastapi.responses import JSONResponse, FileResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402
from pydantic import BaseModel, Field  # noqa: E402

from pipeline import run, DEFAULT_PLATFORMS  # noqa: E402

ROOT = os.path.dirname(os.path.abspath(__file__))
WEB_DIR = os.path.join(ROOT, "web")
SAMPLE_FILE = os.path.join(ROOT, "examples", "sample_data.json")

app = FastAPI(title="电商价格采集对比 API", version="1.0.0")


class SearchRequest(BaseModel):
    keyword: str = Field(..., min_length=1, max_length=64, description="搜索关键词")
    platforms: list[str] | None = Field(None, description="平台列表,缺省三平台")
    limit: int = Field(20, ge=1, le=50, description="每平台抓取上限")
    demo_only: bool = Field(False, description="强制使用演示数据,不触发真实抓取")


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {"ok": True, "ts": int(time.time())}


@app.get("/api/sample")
def get_sample() -> dict[str, Any]:
    """返回初始化示例数据(网页打开即展示)。"""
    if not os.path.exists(SAMPLE_FILE):
        # 兜底:文件不存在时即时生成
        return run("机械键盘", limit=8, demo_only=True)
    with open(SAMPLE_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


@app.post("/api/search")
def search(req: SearchRequest) -> dict[str, Any]:
    """现场运行采集与对比脚本,返回完整结果。"""
    try:
        result = run(
            keyword=req.keyword,
            platforms=req.platforms or list(DEFAULT_PLATFORMS),
            limit=req.limit,
            demo_only=req.demo_only,
        )
        return JSONResponse(content=result)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"pipeline error: {exc}") from exc


# 挂载静态资源(css / js / img)
if os.path.isdir(WEB_DIR):
    app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")


@app.get("/")
def index() -> FileResponse:
    """根路径返回演示页。"""
    path = os.path.join(WEB_DIR, "index.html")
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail="web/index.html not found")
    return FileResponse(path)


def main():
    import uvicorn
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "8000"))
    print(f"[server] 启动于 http://{host}:{port}  (Ctrl+C 退出)")
    uvicorn.run(app, host=host, port=port, log_level="info")


if __name__ == "__main__":
    main()
