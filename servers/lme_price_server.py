"""lme-price-mcp: 金属价格行情 MCP Server

Tools:
  - get_price(commodity, date): 获取指定商品指定日期的价格
  - get_trend(commodity, days): 获取价格趋势
"""
import csv
import logging
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import yfinance as yf

from fastmcp import FastMCP

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(name)s] %(levelname)s: %(message)s")
logger = logging.getLogger(__name__)

mcp = FastMCP(
    name="lme-price-mcp",
    instructions="金属/矿产价格行情服务，提供实时价格和趋势数据",
)

TICKER_MAP = {
    "Cu": "HG=F",
    "Ni": "NIK=F",
    "Li": "LIT",
    "Zn": "ZNC=F",
    "Au": "GC=F",
    "Ag": "SI=F",
    "Fe": "VALE",
}

MOCK_CSV = Path(__file__).parent.parent / "data" / "prices_mock.csv"


def _load_mock_prices() -> dict[str, list[dict]]:
    data: dict[str, list[dict]] = {}
    if not MOCK_CSV.exists():
        return data
    try:
        with open(MOCK_CSV, newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                commodity = row.get("commodity", "")
                if commodity not in data:
                    data[commodity] = []
                data[commodity].append({
                    "date": row.get("date", ""),
                    "commodity": commodity,
                    "price": float(row.get("price", 0)),
                    "currency": row.get("currency", "USD"),
                })
    except Exception as e:
        logger.warning("Failed to load mock CSV: %s", e)
    return data


def _fetch_yfinance(ticker: str, period: str = "5d") -> list[dict]:
    try:
        t = yf.Ticker(ticker)
        hist = t.history(period=period)
        if hist.empty:
            return []
        points = []
        for idx, row in hist.iterrows():
            points.append({
                "date": idx.strftime("%Y-%m-%d"),
                "price": round(float(row["Close"]), 4),
                "currency": "USD",
            })
        return points
    except Exception as e:
        logger.warning("yfinance fetch failed for %s: %s", ticker, e)
        return []


@mcp.tool()
async def get_price(commodity: str, date: str = "") -> dict:
    """获取指定商品在指定日期的价格。

    Args:
        commodity: 商品名称，如 'Cu', 'Ni', 'Li', 'Zn'
        date: 日期 YYYY-MM-DD，默认为今天
    """
    try:
        ticker = TICKER_MAP.get(commodity)
        if not ticker:
            return {"commodity": commodity, "date": date, "price": None, "currency": "USD", "reason": f"Unknown commodity: {commodity}. Supported: {list(TICKER_MAP.keys())}"}

        points = _fetch_yfinance(ticker, period="5d")

        if not points:
            mock_data = _load_mock_prices()
            mock_points = mock_data.get(commodity, [])
            if mock_points:
                target = date or datetime.now(tz=timezone.utc).strftime("%Y-%m-%d")
                match = next((p for p in mock_points if p["date"] == target), None)
                if match:
                    return {**match, "source": "mock"}
                if mock_points:
                    return {**mock_points[-1], "source": "mock", "note": f"Exact date {target} not found, returning latest"}
            return {"commodity": commodity, "date": date, "price": None, "currency": "USD", "reason": "No data available from yfinance or mock"}

        if date:
            match = next((p for p in points if p["date"] == date), None)
            if match:
                return {"commodity": commodity, **match, "source": "yfinance"}
            return {"commodity": commodity, **points[-1], "source": "yfinance", "note": f"Exact date {date} not found, returning latest"}

        latest = points[-1]
        return {"commodity": commodity, **latest, "source": "yfinance"}

    except Exception as e:
        logger.exception("get_price failed")
        return {"commodity": commodity, "date": date, "price": None, "currency": "USD", "reason": str(e)}


@mcp.tool()
async def get_trend(commodity: str, days: int = 30) -> dict:
    """获取指定商品的价格趋势。

    Args:
        commodity: 商品名称
        days: 回溯天数，默认30天
    """
    try:
        if days <= 0:
            return {"commodity": commodity, "days": days, "points": [], "change_pct": None, "reason": "days must be > 0"}

        ticker = TICKER_MAP.get(commodity)
        if not ticker:
            return {"commodity": commodity, "days": days, "points": [], "change_pct": None, "reason": f"Unknown commodity: {commodity}. Supported: {list(TICKER_MAP.keys())}"}

        if days <= 5:
            period = "5d"
        elif days <= 30:
            period = "1mo"
        elif days <= 90:
            period = "3mo"
        elif days <= 180:
            period = "6mo"
        else:
            period = "1y"

        points = _fetch_yfinance(ticker, period=period)

        if not points:
            mock_data = _load_mock_prices()
            mock_points = mock_data.get(commodity, [])
            points = [{"date": p["date"], "price": p["price"], "currency": p["currency"]} for p in mock_points[-days:]]
            if not points:
                return {"commodity": commodity, "days": days, "points": [], "change_pct": None, "reason": "No data available"}

        points = points[-days:] if len(points) > days else points

        change_pct = None
        if len(points) >= 2 and points[0]["price"] > 0:
            change_pct = round((points[-1]["price"] - points[0]["price"]) / points[0]["price"] * 100, 2)

        return {
            "commodity": commodity,
            "days": days,
            "points": points,
            "count": len(points),
            "change_pct": change_pct,
        }

    except Exception as e:
        logger.exception("get_trend failed")
        return {"commodity": commodity, "days": days, "points": [], "change_pct": None, "reason": str(e)}


if __name__ == "__main__":
    mcp.run(transport="streamable-http", host="0.0.0.0", port=8103)
