# PROJECT_CONTEXT.md

## 项目概述
矿权日报 Agent —— 基于 MCP (Model Context Protocol) 协议，通过 3 个 MCP Server + 1 个 Agent Client 实现矿权领域的自动化日报生成。输入自然语言查询，输出 Markdown 简报（新闻摘要 + 储量数据 + 价格走势 + 风险提示 + 引用源链接）。

## 技术栈
| 层级 | 技术 |
|---|---|
| MCP Server | FastMCP (Python) + streamable-http transport |
| Agent 编排 | LangGraph StateGraph + langchain-mcp-adapters |
| LLM | DeepSeek (ChatOpenAI 兼容模式) |
| Web 框架 | FastAPI + Uvicorn |
| PDF 解析 | pdfplumber |
| 价格数据 | yfinance + CSV mock fallback |
| 新闻抓取 | feedparser + trafilatura |
| 配置管理 | pydantic-settings + .env |
| 部署 | Docker Compose (4 容器) |
| 测试 | pytest + httpx + pytest-asyncio |

## 文件职责清单
| 文件 | 职责 | 状态 |
|---|---|---|
| `main.py` | FastAPI 应用入口，uvicorn 启动 | ⬜ 骨架 |
| `config.py` | pydantic-settings 加载环境变量 | ✅ 已完成 |
| `models/schemas.py` | 全部 Pydantic 数据模型 | ✅ 已完成 |
| `agent/app.py` | FastAPI 路由: POST /brief, GET /health | ⬜ 骨架 |
| `agent/graph.py` | LangGraph StateGraph: plan→gather→summarize | ⬜ 骨架 |
| `servers/mining_news_server.py` | MCP Server: search + fetch_article | ⬜ 骨架 |
| `servers/mineral_pdf_server.py` | MCP Server: extract_resources | ⬜ 骨架 |
| `servers/lme_price_server.py` | MCP Server: get_price + get_trend | ⬜ 骨架 |
| `tests/test_main.py` | 测试套件 (6 组 18 个测试) | ✅ 已完成 |
| `requirements.txt` | Python 依赖 | ✅ 已完成 |
| `.gitignore` | Git 忽略配置 | ✅ 已完成 |
| `.env` | 环境变量 (密钥占位) | ✅ 已完成 |

## API 清单
| 方法 | 路径 | 功能 | 状态 |
|---|---|---|---|
| POST | `/brief` | 生成矿权日报简报 | ⬜ 未实现 |
| GET | `/health` | 健康检查 (含 MCP 连通性) | ⬜ 未实现 |

## MCP Tools 清单
| Server | Tool | 功能 | 状态 |
|---|---|---|---|
| mining-news-mcp | `search(query, days)` | 搜索矿业新闻 | ⬜ 未实现 |
| mining-news-mcp | `fetch_article(url)` | 抓取文章正文 | ⬜ 未实现 |
| mineral-pdf-mcp | `extract_resources(pdf_url)` | 提取 NI 43-101 储量数据 | ⬜ 未实现 |
| lme-price-mcp | `get_price(commodity, date)` | 获取商品价格 | ⬜ 未实现 |
| lme-price-mcp | `get_trend(commodity, days)` | 获取价格趋势 | ⬜ 未实现 |

## 数据模型
- `BriefRequest` — 用户输入 (query + days)
- `BriefResponse` / `BriefData` — 简报响应 (markdown + sources + generated_at)
- `Source` — 引用源 (title + url + type)
- `ResourceEstimate` — 储量数据 (category + tonnage + grade + contained_metal)
- `PricePoint` / `PriceTrend` — 价格数据
- `NewsItem` / `ArticleContent` — 新闻数据
- `HealthResponse` / `HealthData` — 健康检查

## 开发进度
- [x] 项目初始化：配置文件、数据模型、测试套件、骨架代码
- [ ] 模块 1：Docker 基础设施 (Dockerfile + docker-compose.yml)
- [ ] 模块 2：3 个 MCP Server 实现
- [ ] 模块 3：Agent 编排 (LangGraph)
- [ ] 模块 4：交付收尾 (mcp-config.json + RUN.md + 冒烟测试)
