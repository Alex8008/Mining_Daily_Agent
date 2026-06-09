# 实现计划

## 技术选型

**LangGraph + 官方 MCP Python SDK (FastMCP, streamable-http transport) + FastAPI + Docker Compose**

- 每个 MCP server 以独立容器运行，用 FastMCP 暴露 `streamable-http` 端点（`/mcp`），符合 MCP 2025 最新 transport 规范
- Agent 容器内：FastAPI 提供 `/brief` 业务接口；LangGraph `StateGraph` 编排；通过 `langchain-mcp-adapters` 的 `MultiServerMCPClient` 以 HTTP 连接 3 个 MCP 容器
- LLM：DeepSeek（`ChatOpenAI` 兼容模式，`base_url=https://api.deepseek.com`）
- Claude Desktop 验证：`mcp-config.json` 使用 `mcp-remote` 代理 HTTP→stdio，无需额外端口暴露

## 文件结构

| # | 文件 | 职责 |
|---|---|---|
| 1 | `docker-compose.yml` | 编排 4 个服务：agent + 3 个 mcp server，定义内网与端口映射 |
| 2 | `Dockerfile` | 多阶段镜像，通过 `CMD` 参数区分 4 个服务启动入口 |
| 3 | `pyproject.toml` | 依赖声明 + ruff/mypy/pytest 配置 |
| 4 | `.env.example` | DeepSeek API Key / 服务 URL 占位 |
| 5 | `RUN.md` | 5 分钟启动指南 + `docker compose up` 一键命令 + 示例请求 |
| 6 | `mcp-config.json` | Claude Desktop / Cursor 接入配置（mcp-remote 代理 HTTP） |
| 7 | `servers/mining_news_server.py` | FastMCP server：`search(query, days)` · `fetch_article(url)`；RSS + trafilatura |
| 8 | `servers/mineral_pdf_server.py` | FastMCP server：`extract_resources(pdf_url)`；pdfplumber + DeepSeek 结构化兜底 |
| 9 | `servers/lme_price_server.py` | FastMCP server：`get_price(commodity, date)` · `get_trend(commodity, days)`；yfinance + CSV mock |
| 10 | `agent/app.py` | FastAPI 入口 `POST /brief` `GET /health` + CLI `python -m agent "<query>"` + Pydantic 模型 |
| 11 | `agent/graph.py` | LangGraph StateGraph 定义：plan → parallel(news/pdf/price) → summarize；MCP client 装配 |
| 12 | `tests/test_smoke.py` | 冒烟测试：每个 MCP tool 单测 + Agent 端到端 mock 测试 |

## 数据模型

定义于 `agent/app.py`：

| Model | 字段 | 类型 | 说明 |
|---|---|---|---|
| `BriefRequest` | `query` | `str` | 用户自然语言输入 |
| | `days` | `int=7` | 新闻/价格回溯窗口 |
| `Source` | `title` | `str` | 引用源标题 |
| | `url` | `HttpUrl` | 引用源链接 |
| | `type` | `Literal["news","pdf","price"]` | 来源类型 |
| `BriefResponse` | `query` | `str` | 回显输入 |
| | `markdown` | `str` | 简报正文（4 段：新闻/储量/价格/风险） |
| | `sources` | `list[Source]` | 全部引用源 |
| | `generated_at` | `datetime` | UTC 时间戳 |
| `ResourceEstimate` | `category` | `Literal["Indicated","Inferred"]` | 储量类别 |
| | `tonnage_mt` | `float \| None` | 矿石量 Mt |
| | `grade` | `float \| None` | 品位（g/t 或 %） |
| | `grade_unit` | `str` | 单位 |
| | `contained_metal` | `float \| None` | 金属量 |
| | `metal_unit` | `str` | oz / t |
| `PricePoint` | `date` / `commodity` / `price` / `currency` | — | 单点行情 |

## API 接口设计

| 方法 | 路径 | 功能 | 请求体关键字段 | 响应体关键字段 |
|---|---|---|---|---|
| POST | `/brief` | 生成矿权日报 | `query: str`, `days: int=7` | `markdown: str`, `sources: list[Source]` |
| GET | `/health` | 健康检查（含 3 个 MCP 连通性） | — | `status: str`, `mcp_servers: dict[str,bool]` |
| GET（MCP内置） | `/mcp` | 各 MCP server 的 streamable-http 端点 | MCP 协议 | MCP 协议 |

## 分模块实现计划

### 模块 1：基础设施（依赖最底层）
- **包含文件**：`pyproject.toml`, `Dockerfile`, `docker-compose.yml`, `.env.example`, `agent/app.py`(骨架)
- **实现内容**：依赖锁定（langgraph / langchain-openai / langchain-mcp-adapters / mcp / fastmcp / fastapi / uvicorn / pdfplumber / yfinance / feedparser / trafilatura / pydantic-settings）；多服务 Dockerfile（同镜像，CMD 切换）；compose 定义 4 个 service + 内网；FastAPI `/health` 桩
- **验收标准**：`docker compose up --build` 全部 4 容器健康，`curl localhost:8000/health` 返回 200
- **测试要点**：
  - 正向：`/health` 返回 `{status:"ok"}`，4 个容器 `docker ps` 状态 healthy
  - 异常：缺失 `DEEPSEEK_API_KEY` 时 agent 容器启动失败并打印明确错误

### 模块 2：三个 MCP Server（并行可独立交付）
- **包含文件**：`servers/mining_news_server.py`, `servers/mineral_pdf_server.py`, `servers/lme_price_server.py`
- **实现内容**：
  - news：feedparser 拉 mining.com + S&P RSS，按 `days` 过滤；`fetch_article` 用 trafilatura 抓正文
  - pdf：预下载 3 份 NI 43-101 至镜像 `/data/pdfs/`，`extract_resources` 先 pdfplumber 找 "Mineral Resource" 表格，文本喂 DeepSeek 结构化为 `ResourceEstimate[]`
  - price：yfinance 拉 commodity ticker（Cu=HG=F / Ni=NIK=F / Li=LIT / Zn=ZNC=F），失败时读 `data/prices_mock.csv`
- **验收标准**：用 `mcp` CLI 或 curl `POST /mcp` 直接调每个 tool 都返回合法 JSON；3 份 PDF 至少 2 份能抽出 Indicated+Inferred 两类
- **测试要点**：
  - 正向：`search("lithium", 7)` 返回 ≥1 条；`get_price("Cu", "2026-06-06")` 返回浮点价格；`extract_resources(pilbara_pdf)` 至少 1 条非 null
  - 异常：`fetch_article("http://invalid")` 返回结构化 error 而非抛栈；`get_price("UNKNOWN", ...)` 返回 `null` + reason；`extract_resources` 抓不到表格时返回空列表不报错

### 模块 3：Agent 编排（依赖模块 2）
- **包含文件**：`agent/graph.py`, `agent/app.py`（完整化）
- **实现内容**：
  - LangGraph `StateGraph`：节点 `plan`（DeepSeek 解析输入→关键词/commodity/公司）→ `gather`（并发调用 3 类 MCP tool，用 `asyncio.gather`）→ `summarize`（DeepSeek 生成 4 段 Markdown，每段末尾插入引用链接）
  - State：`query / plan / news_results / resource_results / price_results / sources / markdown`
  - 启动时 `MultiServerMCPClient` 用 env 中三个 URL 注册并 `get_tools()`
- **验收标准**：`curl -X POST localhost:8000/brief -d '{"query":"给我生成一份关于 Pilbara 锂矿的今日简报"}'` 返回包含 4 段 Markdown 且 `sources` 非空
- **测试要点**：
  - 正向：Pilbara/锂矿查询能产出含"储量"/"价格"/"风险"小标题的 Markdown；sources 数量 ≥ 3
  - 异常：单个 MCP 超时/失败时其他模块结果仍能合成简报（节点级 try/except 降级，对应段写"数据暂不可用"）

### 模块 4：交付物收尾
- **包含文件**：`mcp-config.json`, `RUN.md`, `tests/test_smoke.py`
- **实现内容**：
  - `mcp-config.json`：用 `npx mcp-remote http://localhost:8101/mcp` 形态接入 Claude Desktop
  - `RUN.md`：环境变量 → `docker compose up` → curl 示例 → Claude Desktop 验证步骤
  - smoke 测试：mock MCP client，验证 graph.invoke 流程不抛错；FastAPI TestClient 测 `/health`
- **验收标准**：`pytest -q` 全绿；按 RUN.md 在干净机器上 5 分钟内跑通
- **测试要点**：
  - 正向：`pytest tests/test_smoke.py::test_brief_e2e_mock` 通过；mcp-config.json JSON schema 合法
  - 异常：未设置 API Key 时 smoke 测试明确 skip 而非误报失败

## 优先级

- **P0（必须完成，约 16h）**：模块 1 全部 + 模块 2 三个 server 各自至少 1 个 tool 跑通 + 模块 3 端到端能产出 Markdown + `mcp-config.json` + `RUN.md` + `docker compose up` 一键启动
- **P1（尽量完成，约 5h）**：模块 2 异常分支与降级、并发 `asyncio.gather`、PDF DeepSeek 结构化兜底、`pytest` 冒烟测试、ruff/mypy 通过
- **P2（时间够再做）**：PDF 缓存层、价格 mock CSV 自动生成脚本、`/health` 深度探测 MCP 连通性、Claude Desktop 实机录屏 GIF