from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api.deps import get_current_user
from app.core.rate_limit import limit_assistant_requests
from app.models import User
from app.services.rag_service import answer_question, get_knowledge_index

router = APIRouter(prefix="/assistant", tags=["assistant"])


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1000)


@router.get("/sources")
async def list_knowledge_sources(_user: User = Depends(get_current_user)) -> dict:
    index = get_knowledge_index()
    return {"documents": index.list_documents(), "chunks_count": len(index.chunks)}


@router.post("/ask", dependencies=[Depends(limit_assistant_requests)])
async def ask_assistant(
    payload: AskRequest,
    _user: User = Depends(get_current_user),
) -> dict:
    return answer_question(payload.question)
