import logging

from fastapi import APIRouter, HTTPException

from app.schemas.chat import ChatRequest, ChatResponse
from app.services.agent import get_agent

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest) -> ChatResponse:
    try:
        result = await get_agent().ainvoke(
            {"messages": [{"role": "user", "content": request.message}]}
        )
    except Exception as exc:
        logger.exception("Deep Agent request failed")
        raise HTTPException(
            status_code=502, detail="The agent request failed."
        ) from exc

    content = result["messages"][-1].content
    if isinstance(content, str):
        response_text = content
    elif isinstance(content, list):
        response_text = "".join(
            item.get("text", "")
            for item in content
            if isinstance(item, dict) and item.get("type") == "text"
        )
    else:
        response_text = str(content)

    return ChatResponse(response=response_text)
