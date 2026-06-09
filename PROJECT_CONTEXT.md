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
| `main.py` | FastAPI 应用入口，uvicorn 启动 | ✅ 已完成 |
| `config.py` | pydantic-settings 加载环境变量 | ✅ 已完成 |
| `models/schemas.py` | 全部 Pydantic 数据模型 | ✅ 已完成 |
| `agent/app.py` | FastAPI 路由: POST /brief, GET /health | ✅ 已实现 |
| `agent/graph.py` | LangGraph StateGraph: plan→gather→summarize | ✅ 已实现 |
| `servers/mining_news_server.py` | MCP Server: search + fetch_article | ✅ 已实现 |
| `servers/mineral_pdf_server.py` | MCP Server: extract_resources | ✅ 已实现 |
| `servers/lme_price_server.py` | MCP Server: get_price + get_trend | ✅ 已实现 |
| `tests/test_main.py` | 测试套件 (6 组 18 个测试) | ✅ 已完成 |
| `requirements.txt` | Python 依赖 | ✅ 已完成 |
| `.gitignore` | Git 忽略配置 | ✅ 已完成 |
| `.env` | 环境变量 (密钥占位) | ✅ 已完成 |
| `.env.example` | 环境变量模板 | ✅ 已完成 |
| `pyproject.toml` | 依赖声明 + ruff/mypy/pytest 配置 | ✅ 已完成 |
| `Dockerfile` | 多阶段镜像，CMD 区分 4 个服务 | ✅ 已完成 |
| `docker-compose.yml` | 编排 4 个服务 + mcp-net 内网 | ✅ 已完成 |
| `data/prices_mock.csv` | 价格 mock 数据 (Cu/Ni/Li/Zn 各 10 天) | ✅ 已完成 |
| `mcp-config.json` | Claude Desktop / Cursor 接入配置 (mcp-remote) | ✅ 已完成 |
| `RUN.md` | 5 分钟启动指南 + 验证步骤 | ✅ 已完成 |
| `tests/test_smoke.py` | 冒烟测试 (mock 端到端 + config 校验) | ✅ 已完成 |

## API 清单
| 方法 | 路径 | 功能 | 状态 |
|---|---|---|---|
| POST | `/brief` | 生成矿权日报简报 | ✅ 已实现 |
| GET | `/health` | 健康检查 (含 MCP 连通性) | ✅ 已实现 |

## MCP Tools 清单
| Server | Tool | 功能 | 状态 |
|---|---|---|---|
| mining-news-mcp | `search(query, days)` | 搜索矿业新闻 | ✅ 已实现 |
| mining-news-mcp | `fetch_article(url)` | 抓取文章正文 | ✅ 已实现 |
| mineral-pdf-mcp | `extract_resources(pdf_url)` | 提取 NI 43-101 储量数据 | ✅ 已实现 |
| lme-price-mcp | `get_price(commodity, date)` | 获取商品价格 | ✅ 已实现 |
| lme-price-mcp | `get_trend(commodity, days)` | 获取价格趋势 | ✅ 已实现 |

## 数据模型
- `BriefRequest` — 用户输入 (query + days)
- `BriefResponse` / `BriefData` — 简报响应 (markdown + sources + generated_at)
- `Source` — 引用源 (title + url + type)
- `ResourceEstimate` — 储量数据 (category + tonnage + grade + contained_metal)
- `PricePoint` / `PriceTrend` — 价格数据
- `NewsItem` / `ArticleContent` — 新闻数据
- `HealthResponse` / `HealthData` — 健康检查

## 已解决问题
| 问题 | 根因 | 修复 |
|---|---|---|
| `pip install` 依赖冲突 | `uvicorn[standard]` 的 `watchfiles` extra 与其他包版本冲突 | `requirements.txt` 去掉 `[standard]`，改为 `uvicorn>=0.34.0` |
| `module 'servers' has no attribute` + `module 'agent' has no attribute 'graph'` | 模块级 import 会拉起整个 server 依赖链（feedparser 等），而 pytest 使用 anaconda Python 缺少这些包 | `agent/graph.py` 改为 wrapper 函数 + lazy import（`_call_news_search` 等），测试 patch 这些 wrapper |
| `No module named 'langchain_openai'` / `No module named 'feedparser'` | pytest 使用 anaconda base Python 而非 .venv（日志显示 `/Users/alex/anaconda3/bin/python`） | 全部外部依赖改为 lazy import；用户需 `deactivate && source .venv/bin/activate && pip install -r requirements.txt` 或用 `.venv/bin/pytest` |

## 开发进度
- [x] 项目初始化：配置文件、数据模型、测试套件、骨架代码
- [x] 模块 1：Docker 基础设施 (pyproject.toml + Dockerfile + docker-compose.yml + .env.example + /health)
- [x] 模块 2：3 个 MCP Server 实现 (mining-news / mineral-pdf / lme-price + mock CSV)
- [x] 模块 3：Agent 编排 (LangGraph StateGraph: plan→gather→summarize + /brief 端到端)
- [x] 模块 4：交付收尾 (mcp-config.json + RUN.md + 冒烟测试) ✅ 全部完成
