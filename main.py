"""FastAPI 应用入口"""
import uvicorn

from agent.app import app
from config import settings

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host=settings.agent_host,
        port=settings.agent_port,
        reload=True,
    )
