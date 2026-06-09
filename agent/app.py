"""Agent FastAPI 入口：POST /brief, GET /health"""
import logging

import httpx
from fastapi import FastAPI
from fastapi.responses import JSONResponse

from config import settings
from models.schemas import (
    BriefRequest,
    BriefResponse,
    HealthData,
    HealthResponse,
)

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="矿权日报 Agent",
    description="基于 MCP 协议的矿权日报生成 Agent",
    version="0.1.0",
)

MCP_SERVERS = {
    "mining-news-mcp": settings.mcp_news_url,
    "mineral-pdf-mcp": settings.mcp_pdf_url,
    "lme-price-mcp": settings.mcp_price_url,
}


async def _check_mcp(name: str, url: str) -> tuple[str, bool]:
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(url)
            return name, resp.status_code < 500
    except Exception as e:
        logger.warning("MCP server %s unreachable: %s", name, e)
        return name, False


@app.post("/brief", response_model=BriefResponse)
async def generate_brief(request: BriefRequest) -> JSONResponse:
    """生成矿权日报简报。"""
    return JSONResponse(
        status_code=501,
        content={"code": 501, "data": None, "message": "not implemented"},
    )


@app.get("/health", response_model=HealthResponse)
async def health_check() -> JSONResponse:
    """健康检查，含 MCP server 连通性检测。"""
    try:
        import asyncio

        results = await asyncio.gather(
            *[_check_mcp(name, url) for name, url in MCP_SERVERS.items()]
        )
        mcp_status = dict(results)
        all_ok = all(mcp_status.values())
        return JSONResponse(
            status_code=200,
            content=HealthResponse(
                code=200,
                data=HealthData(
                    status="ok" if all_ok else "degraded",
                    mcp_servers=mcp_status,
                ),
                message="success",
            ).model_dump(),
        )
    except Exception as e:
        logger.exception("Health check failed")
        return JSONResponse(
            status_code=500,
            content={"code": 500, "data": None, "message": str(e)},
        )
