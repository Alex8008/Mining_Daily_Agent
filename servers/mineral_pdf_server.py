"""mineral-pdf-mcp: NI 43-101 PDF 解析 MCP Server

Tools:
  - extract_resources(pdf_url): 从 NI 43-101 报告中提取 Indicated/Inferred 储量数据
"""
import logging

from fastmcp import FastMCP

logger = logging.getLogger(__name__)

mcp = FastMCP(
    name="mineral-pdf-mcp",
    instructions="NI 43-101 矿产报告 PDF 解析服务，提取储量数据",
)


@mcp.tool()
async def extract_resources(pdf_url: str) -> dict:
    """从 NI 43-101 PDF 报告中提取矿产储量数据（Indicated/Inferred）。

    Args:
        pdf_url: PDF文件URL或本地路径
    """
    pass


if __name__ == "__main__":
    mcp.run(transport="streamable-http", host="0.0.0.0", port=8102)
