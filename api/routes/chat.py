# api/routes/chat.py
# Endpoint principal du chat conversationnel DWEXO.
# Flux : Angular → Gemini (intention) → dwexo_service → MCP → réponse multilingue

from fastapi import APIRouter
from pydantic import BaseModel
from typing import Optional
from pathlib import Path
from dotenv import load_dotenv
import os

from agent.graph.graph import build_graph

load_dotenv()

router = APIRouter(tags=["Chat"])

_PROMPT_PATH = Path(__file__).resolve().parent.parent / "prompts" / "finance_agent.txt"
SYSTEM_PROMPT = _PROMPT_PATH.read_text(encoding="utf-8") if _PROMPT_PATH.exists() else ""
_GRAPH = build_graph()

# Mémoire conversationnelle en session
_SESSIONS: dict[str, list] = {}


class ChatRequest(BaseModel):
    message: str
    session_id: str


class ChatResponse(BaseModel):
    response: str
    session_id: str
    transaction_data: Optional[dict] = None
    tool_called: Optional[str] = None
    success: bool = True


@router.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest) -> ChatResponse:
    if req.session_id not in _SESSIONS:
        _SESSIONS[req.session_id] = []
    history = _SESSIONS[req.session_id]

    try:
        initial_state = {
            "messages": [*history, {"role": "user", "content": req.message}],
            "session_id": req.session_id,
            "input_valid": None,
            "input_rejection": None,
            "intent": None,
            "domain_valid": None,
            "rejection_reason": None,
            "tool_name": None,
            "tool_params": None,
            "tool_result": None,
            "transaction_data": None,
            "tool_called": None,
            "error": None,
            "response": None,
            "plan": [],
        }
        result = _GRAPH.invoke(initial_state)
        response_text = result.get("response") or "Je n'ai pas pu traiter cette demande."
        action = result.get("tool_called")

        # Conserver uniquement les échanges utiles à la mémoire conversationnelle.
        history.append({"role": "user", "content": req.message})
        history.append({"role": "assistant", "content": response_text})
        if len(history) > 20:
            history = history[-20:]
        _SESSIONS[req.session_id] = history

        return ChatResponse(
            response=response_text,
            session_id=req.session_id,
            transaction_data=result.get("transaction_data"),
            tool_called=action,
            success=not bool(result.get("error")),
        )

    except Exception as e:
        return ChatResponse(
            response=f"❌ Erreur serveur : {str(e)}",
            session_id=req.session_id,
            success=False,
        )
