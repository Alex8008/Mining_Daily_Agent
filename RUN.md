# RUN.md — 5 分钟启动指南

## 前置条件

- Docker & Docker Compose
- (可选) Node.js 18+ — 仅 Claude Desktop 接入需要

## 1. 配置环境变量

```bash
cp .env.example .env
# 编辑 .env，填入你的 DeepSeek API Key
# DEEPSEEK_API_KEY=sk-xxxx
```

## 2. 一键启动

```bash
docker compose up --build -d
```

等待约 1-2 分钟，4 个容器启动完毕：

| 服务 | 端口 | 说明 |
|---|---|---|
| agent | 8000 | FastAPI 主服务 |
| mining-news-mcp | 8101 | 新闻聚合 MCP Server |
| mineral-pdf-mcp | 8102 | PDF 解析 MCP Server |
| lme-price-mcp | 8103 | 价格行情 MCP Server |

## 3. 验证服务

```bash
# 健康检查
curl http://localhost:8000/health

# 生成简报
curl -X POST http://localhost:8000/brief \
  -H "Content-Type: application/json" \
  -d '{"query":"给我生成一份关于 Pilbara 锂矿的今日简报","days":7}'
```

预期 `/health` 返回：
```json
{"code":200,"data":{"status":"ok","mcp_servers":{"mining-news-mcp":true,"mineral-pdf-mcp":true,"lme-price-mcp":true}},"message":"success"}
```

预期 `/brief` 返回包含 `markdown` 和 `sources` 的 JSON。

## 4. 本地开发（不用 Docker）

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple --trusted-host pypi.tuna.tsinghua.edu.cn

# 分别启动 3 个 MCP server（各开一个终端）
python servers/mining_news_server.py    # :8101
python servers/mineral_pdf_server.py    # :8102
python servers/lme_price_server.py      # :8103

# 修改 .env 中 MCP URL 为 localhost
# MCP_NEWS_URL=http://localhost:8101/mcp
# MCP_PDF_URL=http://localhost:8102/mcp
# MCP_PRICE_URL=http://localhost:8103/mcp

# 启动 Agent
uvicorn main:app --reload --port 8000
```

## 5. 运行测试

```bash
pytest tests/test_smoke.py -v
```

## 6. Claude Desktop / Cursor 接入

1. 确保服务已启动（步骤 2 或 4）
2. 安装 `mcp-remote`：`npm install -g mcp-remote`（如未安装）
3. 将 `mcp-config.json` 的内容合并到 Claude Desktop 配置文件中：
   - macOS: `~/Library/Application Support/Claude/claude_desktop_config.json`
   - Windows: `%APPDATA%\Claude\claude_desktop_config.json`
4. 重启 Claude Desktop
5. 在对话中即可使用 `search`、`fetch_article`、`extract_resources`、`get_price`、`get_trend` 等工具

## 7. 停止服务

```bash
docker compose down
```
