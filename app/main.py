from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI

from app.api.routes import router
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
