import os
from functools import lru_cache
from typing import Any

from deepagents import create_deep_agent

from app.sandbox.docker_backend import get_sandbox_backend

MODEL_NAME = "google_genai:gemini-3.5-flash-lite"


@lru_cache(maxsize=1)
def get_agent() -> Any:
    api_key = os.getenv("GEMINI_API_KEY") 
    if not api_key:
        raise RuntimeError("Set GEMINI_API_KEY or GOOGLE_API_KEY in the environment.")

    # LangChain's Google GenAI integration uses GOOGLE_API_KEY by default.
    os.environ["GOOGLE_API_KEY"] = api_key

    return create_deep_agent(
        model=MODEL_NAME,
        backend=get_sandbox_backend(),
        system_prompt=(
            "You are a helpful assistant with access to one Linux Docker sandbox. "
            "Use the filesystem tools and execute tool provided by the sandbox "
            "backend; they operate on the same container filesystem. Keep project "
            "files under /workspace. Do not claim to have run a command unless "
            "you used execute and received its result."
        ),
    )



