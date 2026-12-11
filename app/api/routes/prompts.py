import logging
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.dependencies import get_current_user
from app.clients.mcp.client_manager import MCPClientManager
from app.database.models.user import User

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/prompts", tags=["MCP Prompts"])

PROMPT_PREFIXES = {
    "assistant": "assistant_",
    "meeting_memory": "meeting_memory_",
}


def _extract_prompt_text(result) -> str:
    """Extract the text body from a rendered MCP prompt."""

    parts: list[str] = []

    for message in getattr(result, "messages", []) or []:
        content = getattr(message, "content", None)

        if isinstance(content, str):
            parts.append(content)
            continue

        if isinstance(content, list):
            for block in content:
                text = block if isinstance(block, str) else getattr(block, "text", None)
                if isinstance(text, str) and text.strip():
                    parts.append(text.strip())
            continue

        text = getattr(content, "text", None)
        if isinstance(text, str) and text.strip():
            parts.append(text.strip())

    return "\n".join(parts)


@router.get("/suggestions")
async def list_prompt_suggestions(
    surface: Literal["assistant", "meeting_memory"] = Query(...),
    current_user: User = Depends(get_current_user),
):
    """Return rendered MCP prompt suggestions for one Recallo UI surface."""

    prefix = PROMPT_PREFIXES[surface]

    try:
        async with MCPClientManager(user_id=current_user.id) as manager:
            prompts = await manager.list_prompts()
            selected = [prompt for prompt in prompts if prompt.name.startswith(prefix)]

            items = []
            for prompt in selected:
                rendered = await manager.render_prompt(prompt.name)
                items.append(
                    {
                        "name": prompt.name,
                        "title": prompt.title or prompt.name,
                        "description": prompt.description or "",
                        "text": _extract_prompt_text(rendered),
                    }
                )

        return {"surface": surface, "items": items}

    except Exception as exc:
        logger.exception(
            "Unable to load %s prompt suggestions for user %s.",
            surface,
            current_user.id,
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Prompt suggestions are temporarily unavailable.",
        ) from exc
