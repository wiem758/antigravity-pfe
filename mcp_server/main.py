
from contextlib import asynccontextmanager

from fastapi import FastAPI

from mcp_server.routers.priorite_factures import (
    router as priorite_factures_router
)
from mcp_server.services.database import engine, init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield
    await engine.dispose()


app = FastAPI(
    title="DWEXO MCP Server",
    lifespan=lifespan,
)

app.include_router(
    priorite_factures_router
)
