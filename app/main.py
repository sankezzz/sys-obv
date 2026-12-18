from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import router
from app.api.workspace import router as workspace_router
from app.sandbox.docker_runner import start_sandbox
from app.services.agent import get_agent

load_dotenv()


@asynccontextmanager
async def lifespan(app: FastAPI):
    start_sandbox()
    get_agent()
    yield


app = FastAPI(title="Sys-Obv Deep Agent", lifespan=lifespan)
app.include_router(router)
app.include_router(workspace_router)

STATIC_DIR = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", include_in_schema=False)
async def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")
