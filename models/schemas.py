from datetime import datetime
from typing import Literal

from pydantic import BaseModel, HttpUrl, Field


class BriefRequest(BaseModel):
    query: str = Field(..., description="用户自然语言输入，如'给我生成一份关于 Pilbara 锂矿的今日简报'")
    days: int = Field(default=7, ge=1, le=90, description="新闻/价格回溯窗口天数")


class Source(BaseModel):
    title: str = Field(..., description="引用源标题")
    url: HttpUrl = Field(..., description="引用源链接")
    type: Literal["news", "pdf", "price"] = Field(..., description="来源类型")


class BriefResponse(BaseModel):
    code: int = Field(default=200)
    data: "BriefData | None" = None
    message: str = "success"


class BriefData(BaseModel):
    query: str = Field(..., description="回显输入")
    markdown: str = Field(..., description="简报正文（新闻摘要 + 储量数据 + 价格走势 + 风险提示）")
    sources: list[Source] = Field(default_factory=list, description="全部引用源")
    generated_at: datetime = Field(default_factory=datetime.utcnow)


class ResourceEstimate(BaseModel):
    category: Literal["Indicated", "Inferred"] = Field(..., description="储量类别")
    tonnage_mt: float | None = Field(default=None, description="矿石量 Mt")
    grade: float | None = Field(default=None, description="品位（g/t 或 %）")
    grade_unit: str = Field(default="", description="品位单位")
    contained_metal: float | None = Field(default=None, description="金属量")
    metal_unit: str = Field(default="", description="金属量单位 oz / t")


class PricePoint(BaseModel):
    date: str = Field(..., description="日期 YYYY-MM-DD")
    commodity: str = Field(..., description="商品名称")
    price: float = Field(..., description="价格")
    currency: str = Field(default="USD", description="货币")


class PriceTrend(BaseModel):
    commodity: str
    days: int
    points: list[PricePoint] = Field(default_factory=list)
    change_pct: float | None = None


class NewsItem(BaseModel):
    title: str
    url: HttpUrl
    published: str = ""
    summary: str = ""


class ArticleContent(BaseModel):
    url: HttpUrl
    title: str = ""
    text: str = ""
    extracted_at: datetime = Field(default_factory=datetime.utcnow)


class HealthResponse(BaseModel):
    code: int = 200
    data: "HealthData | None" = None
    message: str = "success"


class HealthData(BaseModel):
    status: str = "ok"
    mcp_servers: dict[str, bool] = Field(default_factory=dict)


BriefResponse.model_rebuild()
HealthResponse.model_rebuild()
