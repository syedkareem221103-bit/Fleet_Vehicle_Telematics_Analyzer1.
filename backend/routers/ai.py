from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from backend.auth_utils import get_optional_user
from backend.core.ai_copilot import (
    chat_with_copilot,
    generate_csv_ai_insights,
    get_active_ai_provider,
)
from backend.limiter import limiter


router = APIRouter(prefix="/api/ai", tags=["Generative AI Copilot"])


class ChatHistoryItem(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=1500)


class CopilotChatRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=1000)
    history: List[ChatHistoryItem] = Field(default_factory=list, max_length=8)


class CopilotChatResponse(BaseModel):
    answer: str
    engine: str
    engine_label: str
    context_scope: str
    suggested_prompts: List[str]


class CSVInsightsResponse(BaseModel):
    dataset_name: str
    domain_label: str
    engine: str
    engine_label: str
    executive_summary: str
    key_findings: List[str]
    recommendations: List[str]
    suggested_questions: List[str]


class AIStatusResponse(BaseModel):
    provider: str
    label: str


@router.get("/status", response_model=AIStatusResponse)
def ai_status():
    return get_active_ai_provider()


@router.get("/dataset-insights", response_model=CSVInsightsResponse)
@limiter.limit("20/minute")
def get_dataset_insights(request: Request):
    return generate_csv_ai_insights()


@router.post("/dataset-insights", response_model=CSVInsightsResponse)
@limiter.limit("20/minute")
def post_dataset_insights(request: Request):
    return generate_csv_ai_insights()


@router.post("/chat", response_model=CopilotChatResponse)
@limiter.limit("20/minute")
def ai_copilot_chat(
    request: Request,
    payload: CopilotChatRequest,
    user: Optional[Dict[str, Any]] = Depends(get_optional_user),
):
    hist = [{"role": m.role, "content": m.content} for m in payload.history]
    return chat_with_copilot(payload.question.strip(), history=hist, user=user)
