from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.database import init_db
from api.routes import releases, prs


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Create DB tables on startup."""
    await init_db()
    yield


app = FastAPI(
    title="ReleasePilot API",
    description="Git-native release orchestration — Phase 2",
    version="0.2.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],      # tighten this when adding the desktop UI
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(releases.router)
app.include_router(prs.router)


@app.get("/health")
async def health():
    return {"status": "ok", "service": "releasepilot"}