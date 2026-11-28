from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.copilot import FleetCopilot
from app.ai.knowledge import _read_file, knowledge_base
from app.ai.llm import resolve_provider
from app.ai.tools import TOOL_SCHEMAS
from app.api.dependencies.auth import get_current_user, require_roles
from app.core.config import settings
from app.core.database import get_db

router = APIRouter(prefix="/ai", tags=["AI Copilot"], dependencies=[Depends(get_current_user)])


class ChatTurn(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    history: list[ChatTurn] = Field(default_factory=list, max_length=20)


class ChatResponse(BaseModel):
    response: str
    provider: str
    model: str | None = None
    tools_used: list[str] = []
    sources: list[dict] = []


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest, db: AsyncSession = Depends(get_db)):
    reply = await FleetCopilot(db).chat(request.message, [t.model_dump() for t in request.history])
    return ChatResponse(response=reply.answer, provider=reply.provider, model=reply.model,
                        tools_used=list(dict.fromkeys(reply.tools_used)), sources=reply.sources)


@router.get("/status")
async def status():
    provider = resolve_provider()
    return {
        "provider": provider.name if provider else "offline",
        "model": provider.model if provider else "fleetmind-intent-engine",
        "llm_enabled": provider is not None,
        "tools": [t["name"] for t in TOOL_SCHEMAS],
        "knowledge_documents": len(knowledge_base.list_documents()),
    }


@router.get("/knowledge")
async def list_documents():
    return knowledge_base.list_documents()


@router.get("/knowledge/search")
async def search(q: str, k: int = 5):
    return knowledge_base.search(q, k=min(k, 10))


@router.post("/knowledge/upload", dependencies=[Depends(require_roles())],
             summary="Upload a policy document (.md, .txt, .pdf) to the knowledge base (admin)")
async def upload(file: UploadFile = File(...)):
    name = Path(file.filename or "document.txt").name
    if Path(name).suffix.lower() not in (".md", ".txt", ".pdf"):
        raise HTTPException(400, "Only .md, .txt and .pdf files are supported.")
    content = await file.read()
    if len(content) > settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024:
        raise HTTPException(413, f"File exceeds {settings.MAX_UPLOAD_SIZE_MB} MB.")
    target_dir = knowledge_base.directories()[1]
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / name
    target.write_bytes(content)
    try:
        text = _read_file(target)
    except Exception as exc:
        target.unlink(missing_ok=True)
        raise HTTPException(400, f"Could not read document: {exc}") from exc
    if not text.strip():
        target.unlink(missing_ok=True)
        raise HTTPException(400, "Document contains no extractable text.")
    chunks = knowledge_base.add_document(name, text)
    return {"name": name, "chunks": chunks}
