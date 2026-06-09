"""矿权日报 Agent 测试套件

按模块分组：
- TestHealth: /health 接口
- TestBrief: /brief 接口
- TestMiningNewsServer: mining-news-mcp tools
- TestMineralPdfServer: mineral-pdf-mcp tools
- TestLmePriceServer: lme-price-mcp tools
- TestAgentGraph: LangGraph 编排流程
"""
import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from httpx import AsyncClient, ASGITransport

from main import app
from models.schemas import (
    BriefRequest,
    BriefResponse,
    HealthResponse,
    ResourceEstimate,
    PricePoint,
    PriceTrend,
    NewsItem,
    ArticleContent,
    Source,
)


@pytest.fixture
def async_client():
    transport = ASGITransport(app=app)
    return AsyncClient(transport=transport, base_url="http://test")


# ============================================================
# 模块 1: Health 接口
# ============================================================
class TestHealth:
    """GET /health 接口测试"""

    @pytest.mark.asyncio
    async def test_health_returns_200(self, async_client):
        """正向：健康检查返回 200 且包含 status 字段"""
        async with async_client as client:
            resp = await client.get("/health")
            assert resp.status_code == 200
            body = resp.json()
            assert body["code"] == 200
            assert body["data"]["status"] == "ok"
            assert "mcp_servers" in body["data"]

    @pytest.mark.asyncio
    async def test_health_contains_all_mcp_servers(self, async_client):
        """正向：健康检查返回所有 3 个 MCP server 的连通状态"""
        async with async_client as client:
            resp = await client.get("/health")
            body = resp.json()
            servers = body["data"]["mcp_servers"]
            assert "mining-news-mcp" in servers
            assert "mineral-pdf-mcp" in servers
            assert "lme-price-mcp" in servers


# ============================================================
# 模块 2: Brief 接口
# ============================================================
class TestBrief:
    """POST /brief 接口测试"""

    @pytest.mark.asyncio
    async def test_brief_valid_query(self, async_client):
        """正向：合法查询返回 200 + Markdown + sources"""
        async with async_client as client:
            resp = await client.post(
                "/brief",
                json={"query": "给我生成一份关于 Pilbara 锂矿的今日简报", "days": 7},
            )
            assert resp.status_code == 200
            body = resp.json()
            assert body["code"] == 200
            assert "markdown" in body["data"]
            assert "sources" in body["data"]
            assert len(body["data"]["markdown"]) > 0

    @pytest.mark.asyncio
    async def test_brief_empty_query_returns_422(self, async_client):
        """异常：空请求体返回 422"""
        async with async_client as client:
            resp = await client.post("/brief", json={})
            assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_brief_invalid_days_returns_422(self, async_client):
        """异常：days 超出范围返回 422"""
        async with async_client as client:
            resp = await client.post(
                "/brief",
                json={"query": "test", "days": -1},
            )
            assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_brief_response_has_generated_at(self, async_client):
        """正向：响应包含 generated_at 时间戳"""
        async with async_client as client:
            resp = await client.post(
                "/brief",
                json={"query": "Pilbara lithium brief"},
            )
            assert resp.status_code == 200
            body = resp.json()
            assert "generated_at" in body["data"]


# ============================================================
# 模块 3: Mining News MCP Server
# ============================================================
class TestMiningNewsServer:
    """mining-news-mcp tools 测试"""

    @pytest.mark.asyncio
    async def test_search_returns_results(self):
        """正向：search('lithium', 7) 返回至少 1 条新闻"""
        from servers.mining_news_server import search

        result = await search(query="lithium", days=7)
        assert result is not None
        assert isinstance(result, dict)
        assert "items" in result
        assert len(result["items"]) >= 1

    @pytest.mark.asyncio
    async def test_search_empty_query(self):
        """异常：空关键词仍返回结构化结果（不抛异常）"""
        from servers.mining_news_server import search

        result = await search(query="", days=7)
        assert result is not None
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_fetch_article_valid_url(self):
        """正向：fetch_article 返回包含 text 字段的结果"""
        from servers.mining_news_server import fetch_article

        result = await fetch_article(url="https://example.com/article")
        assert result is not None
        assert isinstance(result, dict)
        assert "text" in result

    @pytest.mark.asyncio
    async def test_fetch_article_invalid_url(self):
        """异常：无效URL返回结构化 error 而非抛栈"""
        from servers.mining_news_server import fetch_article

        result = await fetch_article(url="http://invalid-url-that-does-not-exist.test")
        assert result is not None
        assert isinstance(result, dict)
        assert "error" in result


# ============================================================
# 模块 4: Mineral PDF MCP Server
# ============================================================
class TestMineralPdfServer:
    """mineral-pdf-mcp tools 测试"""

    @pytest.mark.asyncio
    async def test_extract_resources_returns_list(self):
        """正向：extract_resources 返回包含 estimates 列表的结果"""
        from servers.mineral_pdf_server import extract_resources

        result = await extract_resources(pdf_url="data/pdfs/sample_ni43101.pdf")
        assert result is not None
        assert isinstance(result, dict)
        assert "estimates" in result

    @pytest.mark.asyncio
    async def test_extract_resources_invalid_pdf(self):
        """异常：不存在的PDF返回空列表不报错"""
        from servers.mineral_pdf_server import extract_resources

        result = await extract_resources(pdf_url="nonexistent.pdf")
        assert result is not None
        assert isinstance(result, dict)
        assert "estimates" in result
        assert isinstance(result["estimates"], list)


# ============================================================
# 模块 5: LME Price MCP Server
# ============================================================
class TestLmePriceServer:
    """lme-price-mcp tools 测试"""

    @pytest.mark.asyncio
    async def test_get_price_valid_commodity(self):
        """正向：get_price('Cu', '2026-06-06') 返回浮点价格"""
        from servers.lme_price_server import get_price

        result = await get_price(commodity="Cu", date="2026-06-06")
        assert result is not None
        assert isinstance(result, dict)
        assert "price" in result
        assert isinstance(result["price"], (int, float))

    @pytest.mark.asyncio
    async def test_get_price_unknown_commodity(self):
        """异常：未知商品返回 null + reason"""
        from servers.lme_price_server import get_price

        result = await get_price(commodity="UNKNOWN", date="2026-06-06")
        assert result is not None
        assert isinstance(result, dict)
        assert result.get("price") is None
        assert "reason" in result

    @pytest.mark.asyncio
    async def test_get_trend_returns_points(self):
        """正向：get_trend('Cu', 30) 返回 points 列表"""
        from servers.lme_price_server import get_trend

        result = await get_trend(commodity="Cu", days=30)
        assert result is not None
        assert isinstance(result, dict)
        assert "points" in result
        assert isinstance(result["points"], list)

    @pytest.mark.asyncio
    async def test_get_trend_invalid_days(self):
        """异常：days=0 返回结构化结果（空列表或 error）"""
        from servers.lme_price_server import get_trend

        result = await get_trend(commodity="Cu", days=0)
        assert result is not None
        assert isinstance(result, dict)


# ============================================================
# 模块 6: Agent Graph 编排
# ============================================================
class TestAgentGraph:
    """LangGraph 编排流程测试"""

    @pytest.mark.asyncio
    async def test_plan_node_extracts_keywords(self):
        """正向：plan_node 解析输入并提取关键词"""
        from agent.graph import plan_node, AgentState

        state = AgentState(
            query="给我生成一份关于 Pilbara 锂矿的今日简报",
            days=7,
            plan={},
            news_results=[],
            resource_results=[],
            price_results=[],
            sources=[],
            markdown="",
        )
        result = await plan_node(state)
        assert result is not None
        assert "plan" in result
        assert "keywords" in result["plan"]

    @pytest.mark.asyncio
    async def test_gather_node_calls_all_mcps(self):
        """正向：gather_node 调用全部 3 个 MCP server"""
        from agent.graph import gather_node, AgentState

        state = AgentState(
            query="Pilbara lithium",
            days=7,
            plan={"keywords": ["Pilbara", "lithium"], "commodity": "Li", "company": "Pilbara Minerals"},
            news_results=[],
            resource_results=[],
            price_results=[],
            sources=[],
            markdown="",
        )
        result = await gather_node(state)
        assert result is not None
        assert "news_results" in result
        assert "resource_results" in result
        assert "price_results" in result

    @pytest.mark.asyncio
    async def test_summarize_node_generates_markdown(self):
        """正向：summarize_node 生成含4段的 Markdown"""
        from agent.graph import summarize_node, AgentState

        state = AgentState(
            query="Pilbara lithium",
            days=7,
            plan={"keywords": ["Pilbara", "lithium"], "commodity": "Li", "company": "Pilbara Minerals"},
            news_results=[{"title": "Test news", "url": "https://example.com", "summary": "test"}],
            resource_results=[{"category": "Indicated", "tonnage_mt": 100.0}],
            price_results=[{"date": "2026-06-06", "commodity": "Li", "price": 15000.0}],
            sources=[],
            markdown="",
        )
        result = await summarize_node(state)
        assert result is not None
        assert "markdown" in result
        assert len(result["markdown"]) > 0

    @pytest.mark.asyncio
    async def test_build_graph_returns_compiled(self):
        """正向：build_graph 返回可编译的 graph 对象"""
        from agent.graph import build_graph

        graph = build_graph()
        assert graph is not None


# 运行命令：pytest tests/test_main.py -v
