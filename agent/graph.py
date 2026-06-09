"""Agent LangGraph 编排：plan → gather → summarize"""
import asyncio
import glob
import json
import logging
import os
from datetime import datetime, timezone
from typing import Any, TypedDict

from config import settings

logger = logging.getLogger(__name__)


class AgentState(TypedDict, total=False):
    query: str
    days: int
    plan: dict[str, Any]
    news_results: list[dict]
    resource_results: list[dict]
    price_results: list[dict]
    sources: list[dict]
    markdown: str


def _get_llm():
    from langchain_openai import ChatOpenAI
    return ChatOpenAI(
        model=settings.deepseek_model,
        api_key=settings.deepseek_api_key,
        base_url=settings.deepseek_base_url,
        temperature=0.3,
        max_tokens=4096,
    )


async def _call_news_search(query: str, days: int) -> dict:
    from servers.mining_news_server import search
    return await search(query=query, days=days)


async def _call_fetch_article(url: str) -> dict:
    from servers.mining_news_server import fetch_article
    return await fetch_article(url=url)


async def _call_extract_resources(pdf_url: str) -> dict:
    from servers.mineral_pdf_server import extract_resources
    return await extract_resources(pdf_url=pdf_url)


async def _call_get_price(commodity: str, date: str = "") -> dict:
    from servers.lme_price_server import get_price
    return await get_price(commodity=commodity, date=date)


async def _call_get_trend(commodity: str, days: int = 30) -> dict:
    from servers.lme_price_server import get_trend
    return await get_trend(commodity=commodity, days=days)


PLAN_PROMPT = """你是一个矿业信息分析助手。请分析用户的查询，提取以下信息并以 JSON 格式返回：
{{
  "keywords": ["关键词列表，用于新闻搜索"],
  "commodity": "主要商品代码(Cu/Ni/Li/Zn/Au/Ag/Fe)，如无法确定则为空字符串",
  "company": "涉及的公司名称，如无法确定则为空字符串",
  "region": "涉及的地区，如无法确定则为空字符串",
  "pdf_search_term": "用于搜索 NI 43-101 报告的关键词"
}}

用户查询: {query}

只返回 JSON，不要其他内容。"""


SUMMARY_PROMPT = """你是一个矿业简报撰写专家。请基于以下数据，生成一份专业的矿权日报简报（Markdown 格式）。

## 用户查询
{query}

## 新闻数据
{news_data}

## 储量数据
{resource_data}

## 价格数据
{price_data}

## 要求
请生成包含以下 4 个部分的 Markdown 简报：

### 1. 新闻摘要
总结最相关的新闻动态，每条附上来源链接。

### 2. 储量数据
整理 NI 43-101 报告中的 Indicated/Inferred 储量数据。如果没有数据，说明"暂无可用的储量数据"。

### 3. 价格走势
分析相关商品的近期价格趋势，包含涨跌幅。

### 4. 风险提示
基于以上信息，给出 2-3 条风险提示。

在每个部分末尾用 Markdown 链接格式标注引用源。
简报日期：{date}"""


async def plan_node(state: AgentState) -> dict:
    """解析用户输入，提取关键词、commodity、公司名。"""
    query = state.get("query", "")
    try:
        llm = _get_llm()
        resp = await llm.ainvoke(PLAN_PROMPT.format(query=query))
        content = resp.content.strip()
        if content.startswith("```"):
            content = content.split("\n", 1)[1].rsplit("```", 1)[0].strip()
        plan = json.loads(content)
    except Exception as e:
        logger.warning("LLM plan parsing failed, using fallback: %s", e)
        tokens = query.replace("，", " ").replace(",", " ").split()
        plan = {
            "keywords": [t for t in tokens if len(t) > 1][:5],
            "commodity": _guess_commodity(query),
            "company": "",
            "region": "",
            "pdf_search_term": query,
        }

    if "keywords" not in plan or not plan["keywords"]:
        plan["keywords"] = [query]

    return {"plan": plan}


def _guess_commodity(query: str) -> str:
    mapping = {
        "铜": "Cu", "copper": "Cu",
        "镍": "Ni", "nickel": "Ni",
        "锂": "Li", "lithium": "Li",
        "锌": "Zn", "zinc": "Zn",
        "金": "Au", "gold": "Au",
        "银": "Ag", "silver": "Ag",
        "铁": "Fe", "iron": "Fe",
    }
    q = query.lower()
    for k, v in mapping.items():
        if k in q:
            return v
    return ""


async def gather_node(state: AgentState) -> dict:
    """并发调用 3 个 MCP server 收集数据。"""
    plan = state.get("plan", {})
    days = state.get("days", 7)
    keywords = plan.get("keywords", [])
    commodity = plan.get("commodity", "")
    search_query = " ".join(keywords) if keywords else state.get("query", "")

    news_results: list[dict] = []
    resource_results: list[dict] = []
    price_results: list[dict] = []
    sources: list[dict] = []

    async def fetch_news():
        nonlocal news_results, sources
        try:
            result = await _call_news_search(query=search_query, days=days)
            items = result.get("items", [])
            news_results = items[:10]
            for item in news_results[:3]:
                if item.get("url"):
                    article = await _call_fetch_article(url=item["url"])
                    if article.get("text"):
                        item["full_text"] = article["text"][:2000]
                    sources.append({
                        "title": item.get("title", ""),
                        "url": item["url"],
                        "type": "news",
                    })
        except Exception as e:
            logger.error("News gathering failed: %s", e)

    async def fetch_resources():
        nonlocal resource_results, sources
        try:
            pdf_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "pdfs")
            pdf_files = glob.glob(os.path.join(pdf_dir, "*.pdf"))
            for pdf_path in pdf_files:
                result = await _call_extract_resources(pdf_url=pdf_path)
                estimates = result.get("estimates", [])
                if estimates:
                    resource_results.extend(estimates)
                    sources.append({
                        "title": f"NI 43-101: {os.path.basename(pdf_path)}",
                        "url": f"file://{pdf_path}",
                        "type": "pdf",
                    })
        except Exception as e:
            logger.error("Resource gathering failed: %s", e)

    async def fetch_prices():
        nonlocal price_results, sources
        try:
            target_commodity = commodity or "Li"
            price_result = await _call_get_price(commodity=target_commodity)
            if price_result.get("price") is not None:
                price_results.append(price_result)
                sources.append({
                    "title": f"{target_commodity} Price Data",
                    "url": f"https://finance.yahoo.com/quote/{target_commodity}",
                    "type": "price",
                })
            trend_result = await _call_get_trend(commodity=target_commodity, days=days)
            if trend_result.get("points"):
                price_results.append({"trend": trend_result})
        except Exception as e:
            logger.error("Price gathering failed: %s", e)

    await asyncio.gather(
        fetch_news(),
        fetch_resources(),
        fetch_prices(),
        return_exceptions=True,
    )

    return {
        "news_results": news_results,
        "resource_results": resource_results,
        "price_results": price_results,
        "sources": sources,
    }


async def summarize_node(state: AgentState) -> dict:
    """基于收集到的数据，生成 4 段 Markdown 简报。"""
    query = state.get("query", "")
    news_results = state.get("news_results", [])
    resource_results = state.get("resource_results", [])
    price_results = state.get("price_results", [])
    sources = state.get("sources", [])

    news_text = json.dumps(news_results[:10], ensure_ascii=False, default=str) if news_results else "暂无新闻数据"
    resource_text = json.dumps(resource_results, ensure_ascii=False, default=str) if resource_results else "暂无储量数据"
    price_text = json.dumps(price_results, ensure_ascii=False, default=str) if price_results else "暂无价格数据"
    today = datetime.now(tz=timezone.utc).strftime("%Y-%m-%d")

    try:
        llm = _get_llm()
        resp = await llm.ainvoke(
            SUMMARY_PROMPT.format(
                query=query,
                news_data=news_text,
                resource_data=resource_text,
                price_data=price_text,
                date=today,
            )
        )
        markdown = resp.content.strip()
    except Exception as e:
        logger.error("LLM summarization failed, generating fallback: %s", e)
        markdown = _fallback_markdown(query, news_results, resource_results, price_results, today)

    return {"markdown": markdown, "sources": sources}


def _fallback_markdown(
    query: str,
    news: list[dict],
    resources: list[dict],
    prices: list[dict],
    date: str,
) -> str:
    sections = [f"# 矿权日报简报\n\n**查询**: {query}\n**日期**: {date}\n"]

    sections.append("## 1. 新闻摘要\n")
    if news:
        for item in news[:5]:
            title = item.get("title", "无标题")
            url = item.get("url", "")
            summary = item.get("summary", "")
            sections.append(f"- **{title}**\n  {summary}\n  [来源]({url})\n")
    else:
        sections.append("数据暂不可用。\n")

    sections.append("## 2. 储量数据\n")
    if resources:
        sections.append("| 类别 | 矿石量 (Mt) | 品位 | 金属量 |\n|---|---|---|---|\n")
        for r in resources:
            cat = r.get("category", "-")
            ton = r.get("tonnage_mt", "-")
            grade = f"{r.get('grade', '-')} {r.get('grade_unit', '')}".strip()
            metal = f"{r.get('contained_metal', '-')} {r.get('metal_unit', '')}".strip()
            sections.append(f"| {cat} | {ton} | {grade} | {metal} |\n")
    else:
        sections.append("数据暂不可用。\n")

    sections.append("\n## 3. 价格走势\n")
    if prices:
        for p in prices:
            if "trend" in p:
                trend = p["trend"]
                change = trend.get("change_pct")
                sections.append(f"- **{trend.get('commodity', '')}** {trend.get('days', '')}天变化: {change}%\n")
            elif "price" in p:
                sections.append(f"- **{p.get('commodity', '')}**: ${p.get('price', 'N/A')} ({p.get('date', '')})\n")
    else:
        sections.append("数据暂不可用。\n")

    sections.append("\n## 4. 风险提示\n")
    sections.append("- 以上数据来自公开渠道，仅供参考，不构成投资建议。\n")
    sections.append("- 矿产资源估算存在不确定性，实际开采量可能与报告数据存在差异。\n")
    sections.append("- 商品价格受全球宏观经济、地缘政治等因素影响，波动风险较大。\n")

    return "\n".join(sections)


def build_graph():
    """构建 LangGraph StateGraph: plan → gather → summarize。"""
    from langgraph.graph import StateGraph, END

    graph = StateGraph(AgentState)

    graph.add_node("plan", plan_node)
    graph.add_node("gather", gather_node)
    graph.add_node("summarize", summarize_node)

    graph.set_entry_point("plan")
    graph.add_edge("plan", "gather")
    graph.add_edge("gather", "summarize")
    graph.add_edge("summarize", END)

    return graph.compile()
