import os
from functools import lru_cache
from typing import Any

from deepagents import create_deep_agent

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
        system_prompt=(
            "You are a helpful assistant. This prototype does not provide "
            "access to a shell, Docker, or external tools."
        ),
    )
