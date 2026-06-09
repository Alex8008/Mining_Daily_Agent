"""mining-news-mcp: 新闻聚合 MCP Server

Tools:
  - search(query, days): 搜索矿业新闻
  - fetch_article(url): 抓取文章正文
"""
import logging
from datetime import datetime, timedelta

from fastmcp import FastMCP

logger = logging.getLogger(__name__)

mcp = FastMCP(
    name="mining-news-mcp",
    instructions="矿业新闻聚合服务，提供新闻搜索和文章抓取功能",
)


@mcp.tool()
async def search(query: str, days: int = 7) -> dict:
    """搜索矿业相关新闻。

    Args:
        query: 搜索关键词，如 'Pilbara lithium'
        days: 回溯天数，默认7天
    """
    pass


@mcp.tool()
async def fetch_article(url: str) -> dict:
    """抓取指定URL的文章正文。

    Args:
        url: 文章链接
    """
    pass


if __name__ == "__main__":
    mcp.run(transport="streamable-http", host="0.0.0.0", port=8101)
