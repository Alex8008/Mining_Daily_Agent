FROM python:3.12-slim AS base

WORKDIR /app

COPY requirements.txt pip_install.sh ./


RUN pip install --no-cache-dir --retries 3 --timeout 30 --upgrade pip \
 && chmod +x pip_install.sh \
 && ./pip_install.sh \
 && rm pip_install.sh


COPY . .


ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONPATH=/app

# --- Agent ---
FROM base AS agent
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --retries=3 \
    CMD python -c "import httpx; r = httpx.get('http://localhost:8000/health'); r.raise_for_status()"
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]

# --- Mining News MCP ---
FROM base AS mining-news-mcp
EXPOSE 8101
HEALTHCHECK --interval=15s --timeout=5s --retries=3 \
    CMD python -c "import httpx; r = httpx.get('http://localhost:8101/mcp'); exit(0 if r.status_code < 500 else 1)"
CMD ["python", "servers/mining_news_server.py"]

# --- Mineral PDF MCP ---
FROM base AS mineral-pdf-mcp
EXPOSE 8102
HEALTHCHECK --interval=15s --timeout=5s --retries=3 \
    CMD python -c "import httpx; r = httpx.get('http://localhost:8102/mcp'); exit(0 if r.status_code < 500 else 1)"
CMD ["python", "servers/mineral_pdf_server.py"]

# --- LME Price MCP ---
FROM base AS lme-price-mcp
EXPOSE 8103
HEALTHCHECK --interval=15s --timeout=5s --retries=3 \
    CMD python -c "import httpx; r = httpx.get('http://localhost:8103/mcp'); exit(0 if r.status_code < 500 else 1)"
CMD ["python", "servers/lme_price_server.py"]
