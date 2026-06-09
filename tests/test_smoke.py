"""冒烟测试：mock MCP tool 调用，验证 graph + FastAPI 端到端流程。

未设置 DEEPSEEK_API_KEY 时自动 skip LLM 相关测试。
"""
import json
import os

import pytest
from unittest.mock import AsyncMock, patch
from httpx import AsyncClient, ASGITransport

from main import app
from config import settings


HAS_API_KEY = bool(settings.deepseek_api_key and settings.deepseek_api_key != "sk-your-deepseek-api-key-here")


@pytest.fixture
def async_client():
    transport = ASGITransport(app=app)
    return AsyncClient(transport=transport, base_url="http://test")


# ============================================================
# Health 冒烟
# ============================================================
class TestHealthSmoke:

    @pytest.mark.asyncio
    async def test_health_returns_200(self, async_client):
        async with async_client as client:
            resp = await client.get("/health")
            assert resp.status_code == 200
            body = resp.json()
            assert body["code"] == 200
            assert "mcp_servers" in body["data"]


# ============================================================
# Brief 端到端 mock
# ============================================================
class TestBriefE2EMock:

    @pytest.mark.asyncio
    async def test_brief_e2e_mock(self, async_client):
        """mock 掉 3 个 MCP tool + LLM，验证 graph 流程不抛错。"""
        mock_news = AsyncMock(return_value={
            "items": [
                {"title": "Pilbara Minerals expands lithium output", "url": "https://example.com/news1", "published": "2026-06-09", "summary": "Pilbara Minerals announced expansion plans."},
            ],
            "count": 1,
            "query": "Pilbara lithium",
            "days": 7,
        })
        mock_fetch = AsyncMock(return_value={
            "url": "https://example.com/news1",
            "title": "Pilbara Minerals expands lithium output",
            "text": "Pilbara Minerals Ltd has announced plans to expand lithium production at its Pilgangoora operation.",
            "extracted_at": "2026-06-09T00:00:00Z",
        })
        mock_extract = AsyncMock(return_value={
            "pdf_url": "test.pdf",
            "estimates": [
                {"category": "Indicated", "tonnage_mt": 156.0, "grade": 1.2, "grade_unit": "%", "contained_metal": 1.87, "metal_unit": "Mt"},
                {"category": "Inferred", "tonnage_mt": 52.0, "grade": 1.0, "grade_unit": "%", "contained_metal": 0.52, "metal_unit": "Mt"},
            ],
            "count": 2,
        })
        mock_get_price = AsyncMock(return_value={
            "commodity": "Li",
            "date": "2026-06-09",
            "price": 15480.0,
            "currency": "USD",
            "source": "mock",
        })
        mock_get_trend = AsyncMock(return_value={
            "commodity": "Li",
            "days": 7,
            "points": [
                {"date": "2026-06-03", "price": 15180.0, "currency": "USD"},
                {"date": "2026-06-09", "price": 15480.0, "currency": "USD"},
            ],
            "count": 2,
            "change_pct": 1.97,
        })

        mock_llm_response = AsyncMock()
        mock_llm_response.content = json.dumps({
            "keywords": ["Pilbara", "lithium"],
            "commodity": "Li",
            "company": "Pilbara Minerals",
            "region": "Western Australia",
            "pdf_search_term": "Pilbara lithium NI 43-101",
        })

        mock_summary_response = AsyncMock()
        mock_summary_response.content = """# 矿权日报简报

## 1. 新闻摘要
- Pilbara Minerals 宣布扩大锂矿产量 [来源](https://example.com/news1)

## 2. 储量数据
| 类别 | 矿石量 (Mt) | 品位 | 金属量 |
|---|---|---|---|
| Indicated | 156.0 | 1.2% | 1.87 Mt |
| Inferred | 52.0 | 1.0% | 0.52 Mt |

## 3. 价格走势
- Li: $15,480.0 (2026-06-09), 7天变化: +1.97%

## 4. 风险提示
- 锂价波动风险
- 产能扩张不及预期风险
"""

        mock_llm_instance = AsyncMock()
        call_count = 0

        async def side_effect(prompt):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                return mock_llm_response
            return mock_summary_response

        mock_llm_instance.ainvoke = AsyncMock(side_effect=side_effect)

        with patch("servers.mining_news_server.search", mock_news), \
             patch("servers.mining_news_server.fetch_article", mock_fetch), \
             patch("servers.mineral_pdf_server.extract_resources", mock_extract), \
             patch("servers.lme_price_server.get_price", mock_get_price), \
             patch("servers.lme_price_server.get_trend", mock_get_trend), \
             patch("agent.graph._get_llm", return_value=mock_llm_instance):

            async with async_client as client:
                resp = await client.post(
                    "/brief",
                    json={"query": "给我生成一份关于 Pilbara 锂矿的今日简报", "days": 7},
                )
                assert resp.status_code == 200
                body = resp.json()
                assert body["code"] == 200
                assert body["data"] is not None
                assert "markdown" in body["data"]
                assert len(body["data"]["markdown"]) > 0
                assert "sources" in body["data"]
                assert "generated_at" in body["data"]

    @pytest.mark.asyncio
    async def test_brief_degraded_single_mcp_fail(self, async_client):
        """单个 MCP 失败时，其他模块结果仍能合成简报。"""
        mock_news = AsyncMock(side_effect=Exception("news server down"))
        mock_extract = AsyncMock(return_value={"pdf_url": "t.pdf", "estimates": [], "count": 0})
        mock_get_price = AsyncMock(return_value={"commodity": "Li", "date": "2026-06-09", "price": 15000.0, "currency": "USD", "source": "mock"})
        mock_get_trend = AsyncMock(return_value={"commodity": "Li", "days": 7, "points": [], "count": 0, "change_pct": None})

        mock_llm_response = AsyncMock()
        mock_llm_response.content = json.dumps({"keywords": ["test"], "commodity": "Li", "company": "", "region": "", "pdf_search_term": "test"})
        mock_summary_response = AsyncMock()
        mock_summary_response.content = "# Fallback brief\n\n## 1. 新闻摘要\n数据暂不可用\n"

        mock_llm_instance = AsyncMock()
        call_count = 0

        async def side_effect(prompt):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                return mock_llm_response
            return mock_summary_response

        mock_llm_instance.ainvoke = AsyncMock(side_effect=side_effect)

        with patch("servers.mining_news_server.search", mock_news), \
             patch("servers.mining_news_server.fetch_article", AsyncMock()), \
             patch("servers.mineral_pdf_server.extract_resources", mock_extract), \
             patch("servers.lme_price_server.get_price", mock_get_price), \
             patch("servers.lme_price_server.get_trend", mock_get_trend), \
             patch("agent.graph._get_llm", return_value=mock_llm_instance):

            async with async_client as client:
                resp = await client.post("/brief", json={"query": "test", "days": 7})
                assert resp.status_code == 200
                body = resp.json()
                assert body["code"] == 200
                assert body["data"]["markdown"] is not None


# ============================================================
# MCP config 合法性
# ============================================================
class TestMcpConfig:

    def test_mcp_config_valid_json(self):
        config_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "mcp-config.json")
        with open(config_path) as f:
            config = json.load(f)
        assert "mcpServers" in config
        assert "mining-news-mcp" in config["mcpServers"]
        assert "mineral-pdf-mcp" in config["mcpServers"]
        assert "lme-price-mcp" in config["mcpServers"]

    def test_mcp_config_has_command_and_args(self):
        config_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "mcp-config.json")
        with open(config_path) as f:
            config = json.load(f)
        for name, server in config["mcpServers"].items():
            assert "command" in server, f"{name} missing 'command'"
            assert "args" in server, f"{name} missing 'args'"
            assert isinstance(server["args"], list), f"{name} 'args' must be a list"


# ============================================================
# Graph 构建
# ============================================================
class TestGraphSmoke:

    def test_build_graph_returns_runnable(self):
        from agent.graph import build_graph
        graph = build_graph()
        assert graph is not None
        assert hasattr(graph, "ainvoke")

    @pytest.mark.asyncio
    @pytest.mark.skipif(not HAS_API_KEY, reason="DEEPSEEK_API_KEY not set")
    async def test_plan_node_live(self):
        """仅在有 API Key 时运行：验证 plan_node 能解析查询。"""
        from agent.graph import plan_node
        result = await plan_node({"query": "Pilbara lithium mining brief", "days": 7})
        assert "plan" in result
        assert "keywords" in result["plan"]


# 运行命令：pytest tests/test_smoke.py -v
