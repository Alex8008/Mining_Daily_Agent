"""mineral-pdf-mcp: NI 43-101 PDF 解析 MCP Server

Tools:
  - extract_resources(pdf_url): 从 NI 43-101 报告中提取 Indicated/Inferred 储量数据
"""
import logging
import os
import re
import tempfile
from pathlib import Path

import httpx
import pdfplumber

from fastmcp import FastMCP

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(name)s] %(levelname)s: %(message)s")
logger = logging.getLogger(__name__)

mcp = FastMCP(
    name="mineral-pdf-mcp",
    instructions="NI 43-101 矿产报告 PDF 解析服务，提取储量数据",
)

RESOURCE_KEYWORDS = ["mineral resource", "indicated", "inferred", "measured", "tonnage", "grade"]


def _download_pdf(pdf_url: str) -> str | None:
    if os.path.isfile(pdf_url):
        return pdf_url
    try:
        with httpx.Client(timeout=30.0, follow_redirects=True) as client:
            resp = client.get(pdf_url)
            resp.raise_for_status()
            tmp = tempfile.NamedTemporaryFile(suffix=".pdf", delete=False)
            tmp.write(resp.content)
            tmp.close()
            return tmp.name
    except Exception as e:
        logger.error("Failed to download PDF %s: %s", pdf_url, e)
        return None


def _extract_tables_from_pdf(pdf_path: str) -> list[dict]:
    estimates: list[dict] = []
    try:
        with pdfplumber.open(pdf_path) as pdf:
            for page in pdf.pages:
                text = page.extract_text() or ""
                text_lower = text.lower()

                if not any(kw in text_lower for kw in RESOURCE_KEYWORDS):
                    continue

                tables = page.extract_tables()
                for table in tables:
                    if not table or len(table) < 2:
                        continue
                    header = [str(cell).lower().strip() if cell else "" for cell in table[0]]
                    if not any(kw in " ".join(header) for kw in ["resource", "tonnage", "grade", "category", "indicated", "inferred"]):
                        continue
                    for row in table[1:]:
                        parsed = _parse_resource_row(header, row)
                        if parsed:
                            estimates.append(parsed)

                if not estimates:
                    line_estimates = _extract_from_text(text)
                    estimates.extend(line_estimates)

    except Exception as e:
        logger.exception("Failed to extract from PDF %s", pdf_path)

    return estimates


def _parse_resource_row(header: list[str], row: list) -> dict | None:
    cells = [str(cell).strip() if cell else "" for cell in row]
    row_text = " ".join(cells).lower()

    category = None
    if "indicated" in row_text:
        category = "Indicated"
    elif "inferred" in row_text:
        category = "Inferred"
    elif "measured" in row_text:
        category = "Indicated"
    else:
        return None

    tonnage = None
    grade = None
    grade_unit = ""
    contained_metal = None
    metal_unit = ""

    for i, h in enumerate(header):
        if i >= len(cells):
            break
        val = _parse_number(cells[i])
        if val is None:
            continue
        if any(kw in h for kw in ["tonnage", "tonnes", "mt", "ton"]):
            tonnage = val
        elif any(kw in h for kw in ["grade", "%", "g/t", "ppm"]):
            grade = val
            if "%" in h:
                grade_unit = "%"
            elif "g/t" in h:
                grade_unit = "g/t"
            elif "ppm" in h:
                grade_unit = "ppm"
            else:
                grade_unit = "%"
        elif any(kw in h for kw in ["contained", "metal", "oz", "lbs"]):
            contained_metal = val
            if "oz" in h:
                metal_unit = "oz"
            elif "lb" in h:
                metal_unit = "lbs"
            else:
                metal_unit = "t"

    return {
        "category": category,
        "tonnage_mt": tonnage,
        "grade": grade,
        "grade_unit": grade_unit,
        "contained_metal": contained_metal,
        "metal_unit": metal_unit,
    }


def _extract_from_text(text: str) -> list[dict]:
    estimates = []
    patterns = [
        (r"(?i)(indicated)\s+.*?([\d,.]+)\s*(?:mt|million\s*tonn)", "Indicated"),
        (r"(?i)(inferred)\s+.*?([\d,.]+)\s*(?:mt|million\s*tonn)", "Inferred"),
    ]
    for pattern, category in patterns:
        for m in re.finditer(pattern, text):
            tonnage = _parse_number(m.group(2))
            if tonnage is not None:
                estimates.append({
                    "category": category,
                    "tonnage_mt": tonnage,
                    "grade": None,
                    "grade_unit": "",
                    "contained_metal": None,
                    "metal_unit": "",
                })
    return estimates


def _parse_number(s: str) -> float | None:
    try:
        cleaned = s.replace(",", "").replace(" ", "").strip()
        if not cleaned:
            return None
        return float(cleaned)
    except (ValueError, TypeError):
        return None


@mcp.tool()
async def extract_resources(pdf_url: str) -> dict:
    """从 NI 43-101 PDF 报告中提取矿产储量数据（Indicated/Inferred）。

    Args:
        pdf_url: PDF文件URL或本地路径
    """
    try:
        pdf_path = _download_pdf(pdf_url)
        if not pdf_path:
            return {"pdf_url": pdf_url, "estimates": [], "error": f"Cannot access PDF: {pdf_url}"}

        estimates = _extract_tables_from_pdf(pdf_path)

        if pdf_path != pdf_url and os.path.exists(pdf_path):
            os.unlink(pdf_path)

        return {
            "pdf_url": pdf_url,
            "estimates": estimates,
            "count": len(estimates),
        }

    except Exception as e:
        logger.exception("extract_resources failed")
        return {"pdf_url": pdf_url, "estimates": [], "error": str(e)}


if __name__ == "__main__":
    mcp.run(transport="streamable-http", host="0.0.0.0", port=8102)
