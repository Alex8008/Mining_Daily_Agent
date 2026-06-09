"""Agent FastAPI 入口：POST /brief, GET /health"""
import logging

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


@app.post("/brief", response_model=BriefResponse)
async def generate_brief(request: BriefRequest) -> JSONResponse:
    """生成矿权日报简报。"""
    pass


@app.get("/health", response_model=HealthResponse)
async def health_check() -> JSONResponse:
    """健康检查，含 MCP server 连通性检测。"""
    pass
