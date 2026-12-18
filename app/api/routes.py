import asyncio
import json
import logging
from collections.abc import AsyncIterator
from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from app.schemas.chat import ChatRequest, ChatResponse
from app.services.agent import get_agent

logger = logging.getLogger(__name__)
router = APIRouter()
agent_run_lock = asyncio.Lock()


def _message_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(
            item.get("text", "")
            for item in content
            if isinstance(item, dict) and item.get("type") == "text"
        )
    return str(content)


def _sse(event: str, data: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, default=str)}\n\n"


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest) -> ChatResponse:
    try:
        async with agent_run_lock:
            result = await get_agent().ainvoke(
                {"messages": [{"role": "user", "content": request.message}]},
                config={"recursion_limit": 50},
            )
    except Exception as exc:
        logger.exception("Deep Agent request failed")
        raise HTTPException(
            status_code=502, detail="The agent request failed."
        ) from exc

    response_text = _message_text(result["messages"][-1].content)
    return ChatResponse(response=response_text)


@router.post("/chat/stream")
async def stream_chat(request: ChatRequest) -> StreamingResponse:
    async def events() -> AsyncIterator[str]:
        async with agent_run_lock:
            yield _sse("run_started", {"status": "Agent run started."})
            try:
                async for event in get_agent().astream_events(
                    {"messages": [{"role": "user", "content": request.message}]},
                    version="v2",
                    config={"recursion_limit": 50},
                ):
                    event_name = event.get("event")
                    event_data = event.get("data", {})

                    if event_name == "on_tool_start":
                        yield _sse(
                            "tool_started",
                            {
                                "tool": event.get("name"),
                                "input": event_data.get("input"),
                            },
                        )
                    elif event_name == "on_tool_end":
                        output = event_data.get("output", "")
                        if isinstance(output, str):
                            output_text = output
                        elif hasattr(output, "content"):
                            output_text = _message_text(output.content)
                        else:
                            output_text = str(output)
                        yield _sse(
                            "tool_finished",
                            {
                                "tool": event.get("name"),
                                "output": output_text[:20_000],
                            },
                        )
                    elif event_name == "on_chat_model_end":
                        message = event_data.get("output")
                        if message is None or getattr(message, "tool_calls", None):
                            continue
                        text = _message_text(getattr(message, "content", ""))
                        if text:
                            yield _sse("assistant_message", {"text": text})

                yield _sse("run_finished", {"status": "completed"})
            except Exception:
                logger.exception("Streaming Deep Agent run failed")
                yield _sse(
                    "run_failed",
                    {"message": "The agent run failed. Check the API server logs."},
                )

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
