"""Agent LangGraph 编排：plan → gather → summarize"""
import logging
from typing import Any

logger = logging.getLogger(__name__)


class AgentState(dict):
    """LangGraph State，包含流转数据。"""

    query: str
    days: int
    plan: dict[str, Any]
    news_results: list[dict]
    resource_results: list[dict]
    price_results: list[dict]
    sources: list[dict]
    markdown: str


async def plan_node(state: AgentState) -> AgentState:
    """解析用户输入，提取关键词、commodity、公司名。"""
    pass


async def gather_node(state: AgentState) -> AgentState:
    """并发调用 3 个 MCP server 收集数据。"""
    pass


async def summarize_node(state: AgentState) -> AgentState:
    """基于收集到的数据，生成 4 段 Markdown 简报。"""
    pass


def build_graph():
    """构建 LangGraph StateGraph: plan → gather → summarize。"""
    pass
