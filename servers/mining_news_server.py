"""mining-news-mcp: 新闻聚合 MCP Server

Tools:
  - search(query, days): 搜索矿业新闻 (feedparser + RSS)
  - fetch_article(url): 抓取文章正文 (trafilatura)
"""
import logging
from datetime import datetime, timedelta, timezone

import feedparser
import trafilatura

from fastmcp import FastMCP

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(name)s] %(levelname)s: %(message)s")
logger = logging.getLogger(__name__)

mcp = FastMCP(
    name="mining-news-mcp",
    instructions="矿业新闻聚合服务，提供新闻搜索和文章抓取功能",
)

RSS_FEEDS = [
    "https://www.mining.com/feed/",
    "https://www.mining-technology.com/feed/",
    "https://www.reuters.com/markets/commodities/rss",
]


def _parse_date(entry: dict) -> datetime | None:
    if hasattr(entry, "published_parsed") and entry.published_parsed:
        from time import mktime
        return datetime.fromtimestamp(mktime(entry.published_parsed), tz=timezone.utc)
    return None


@mcp.tool()
async def search(query: str, days: int = 7) -> dict:
    """搜索矿业相关新闻。

    Args:
        query: 搜索关键词，如 'Pilbara lithium'
        days: 回溯天数，默认7天
    """
    try:
        cutoff = datetime.now(tz=timezone.utc) - timedelta(days=days)
        keywords = [kw.strip().lower() for kw in query.split() if kw.strip()]
        items: list[dict] = []

        for feed_url in RSS_FEEDS:
            try:
                feed = feedparser.parse(feed_url)
                for entry in feed.entries:
                    title = getattr(entry, "title", "")
                    summary = getattr(entry, "summary", "")
                    text = f"{title} {summary}".lower()

                    if not keywords or any(kw in text for kw in keywords):
                        pub_date = _parse_date(entry)
                        if pub_date and pub_date < cutoff:
                            continue
                        items.append({
                            "title": title,
                            "url": getattr(entry, "link", ""),
                            "published": getattr(entry, "published", ""),
                            "summary": summary[:300],
                        })
            except Exception as e:
                logger.warning("Failed to parse feed %s: %s", feed_url, e)

        items = items[:20]
        return {"items": items, "count": len(items), "query": query, "days": days}

    except Exception as e:
        logger.exception("search failed")
        return {"items": [], "count": 0, "query": query, "error": str(e)}


@mcp.tool()
async def fetch_article(url: str) -> dict:
    """抓取指定URL的文章正文。

    Args:
        url: 文章链接
    """
    try:
        downloaded = trafilatura.fetch_url(url)
        if not downloaded:
            return {"url": url, "title": "", "text": "", "error": f"Failed to download: {url}"}

        text = trafilatura.extract(downloaded, include_comments=False, include_tables=True) or ""
        metadata = trafilatura.extract(downloaded, output_format="xmltei", include_comments=False)
        title = ""
        if metadata:
            import re
            m = re.search(r"<title[^>]*>([^<]+)</title>", metadata)
            if m:
                title = m.group(1)

        return {
            "url": url,
            "title": title,
            "text": text[:5000],
            "extracted_at": datetime.now(tz=timezone.utc).isoformat(),
        }

    except Exception as e:
        logger.exception("fetch_article failed for %s", url)
        return {"url": url, "title": "", "text": "", "error": str(e)}


if __name__ == "__main__":
    mcp.run(transport="streamable-http", host="0.0.0.0", port=8101)
