"""lme-price-mcp: 金属价格行情 MCP Server

Tools:
  - get_price(commodity, date): 获取指定商品指定日期的价格
  - get_trend(commodity, days): 获取价格趋势
"""
import logging

from fastmcp import FastMCP

logger = logging.getLogger(__name__)

mcp = FastMCP(
    name="lme-price-mcp",
    instructions="金属/矿产价格行情服务，提供实时价格和趋势数据",
)


@mcp.tool()
async def get_price(commodity: str, date: str = "") -> dict:
    """获取指定商品在指定日期的价格。

    Args:
        commodity: 商品名称，如 'Cu', 'Ni', 'Li', 'Zn'
        date: 日期 YYYY-MM-DD，默认为今天
    """
    pass


@mcp.tool()
async def get_trend(commodity: str, days: int = 30) -> dict:
    """获取指定商品的价格趋势。

    Args:
        commodity: 商品名称
        days: 回溯天数，默认30天
    """
    pass


if __name__ == "__main__":
    mcp.run(transport="streamable-http", host="0.0.0.0", port=8103)
