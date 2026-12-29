"""
FastAPI application for ArchiveGPT System.

Exposes search modes (llm, search) over HTTP with
support for chat history via previous_response_id.

Endpoints:
    GET  /health           — liveness check
    POST /v1/query         — text query
    POST /v1/query/doc     — PDF document query (by URL)
    POST /v1/query/image   — image / screenshot query (by URL)
"""
import asyncio
import hashlib
import json
import logging
import re
from pathlib import Path
from typing import Any, AsyncGenerator, Dict, List, Literal, Optional
from uuid import uuid4

from fastapi import FastAPI, File, HTTPException, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from confs import config
from confs import config
from aitools.llm import LLMHelper
from databases.gallery_db import GalleryRepository
from databases.graph_db import ArchiveGraphSearcher
from searchers.search import ArchiveGPTSearch

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Application
# ---------------------------------------------------------------------------
app = FastAPI(
    title="ArchiveGPT System API",
    description=(
        "REST API ArchiveGPT для поиска по архивным документам и связям. "
        "Поддерживает режимы llm / search "
        "и управление историей "
        "диалога через previous_response_id."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Singleton searcher (lazy init on first request)
# ---------------------------------------------------------------------------
_searcher: Optional[ArchiveGPTSearch] = None
_llm_helper: Optional[LLMHelper] = None
_gallery_repository: Optional[GalleryRepository] = None
_archive_sync_lock = asyncio.Lock()
_archive_ai_checked_hashes: set[str] = set()


def get_searcher() -> ArchiveGPTSearch:
    """Return or create the singleton ArchiveGPTSearch instance."""
    global _searcher
    if _searcher is None:
        _searcher = ArchiveGPTSearch(top_k=3, n_llm_questions=10)
    return _searcher


def get_llm_helper() -> LLMHelper:
    """Return or create singleton LLM helper instance."""
    global _llm_helper
    if _llm_helper is None:
        _llm_helper = LLMHelper()
    return _llm_helper


def get_gallery_repository() -> GalleryRepository:
    """Return or create singleton gallery repository instance."""
    global _gallery_repository
    if _gallery_repository is None:
        _gallery_repository = GalleryRepository(config.GALLERY_DB_PATH)
    return _gallery_repository


# ---------------------------------------------------------------------------
# Request / Response schemas
# ---------------------------------------------------------------------------

SearchMode = Literal["llm", "search"]
LangCode = Literal["ru", "kg"]
ArchiveSyncMode = Literal["forward", "backward", "forward_backward"]

SUPPORTED_CARD_UPLOAD_SUFFIXES = {
    ".txt",
    ".md",
    ".markdown",
    ".pdf",
    ".docx",
}

DOCUMENTS_DIR = Path(__file__).resolve().parents[1] / "documents"


def _sanitize_filename(value: str) -> str:
    """Sanitize filename fragments for safe storage inside documents/ folder."""
    cleaned = re.sub(r"[^a-zA-Z0-9._-]+", "_", str(value or "")).strip("._-")
    return cleaned or "document"


def _ensure_documents_dir() -> Path:
    """Ensure local documents folder exists and return its path."""
    DOCUMENTS_DIR.mkdir(parents=True, exist_ok=True)
    return DOCUMENTS_DIR


def _to_documents_source_ref(path: Path) -> str:
    """Convert absolute file path into stable source reference for graph links."""
    documents_root = _ensure_documents_dir().resolve()
    safe_path = path.resolve()

    try:
        relative = safe_path.relative_to(documents_root)
        return f"documents/{relative.as_posix()}"
    except ValueError:
        return safe_path.name


def _persist_uploaded_file(
    original_name: str,
    file_bytes: bytes,
) -> tuple[Path, str]:
    """Persist uploaded file bytes into documents/ and return file path + source ref."""
    safe_original = (original_name or "uploaded.txt").strip() or "uploaded.txt"
    suffix = Path(safe_original).suffix.lower() or ".txt"
    stem = _sanitize_filename(Path(safe_original).stem)
    digest = hashlib.sha256(file_bytes).hexdigest()

    documents_root = _ensure_documents_dir()
    target_path = documents_root / f"{stem}-{digest[:12]}{suffix}"
    if target_path.exists() and target_path.read_bytes() != file_bytes:
        target_path = documents_root / f"{stem}-{digest[:12]}-{uuid4().hex[:8]}{suffix}"

    if not target_path.exists():
        target_path.write_bytes(file_bytes)

    return target_path, _to_documents_source_ref(target_path)


def _persist_text_as_document(
    text: str,
    title_hint: Optional[str],
) -> tuple[Path, str]:
    """Persist raw text as .txt source inside documents/ and return source ref."""
    safe_title = _sanitize_filename(title_hint or "text-input")
    encoded = text.encode("utf-8")
    digest = hashlib.sha256(encoded).hexdigest()

    documents_root = _ensure_documents_dir()
    target_path = documents_root / f"{safe_title}-{digest[:12]}.txt"
    if not target_path.exists():
        target_path.write_text(text, encoding="utf-8")

    return target_path, _to_documents_source_ref(target_path)


def _iter_documents_for_archive() -> List[Path]:
    """Return sorted supported files from local documents directory."""
    documents_root = _ensure_documents_dir()
    files = [
        path
        for path in documents_root.rglob("*")
        if path.is_file() and path.suffix.lower() in SUPPORTED_CARD_UPLOAD_SUFFIXES
    ]
    files.sort(key=lambda item: item.as_posix().lower())
    return files


def _title_from_document_path(path: Path) -> str:
    """Build deterministic card title from local document filename."""
    normalized = re.sub(r"[_\-]+", " ", path.stem).strip()
    normalized = re.sub(r"\s+", " ", normalized)
    return normalized or "Untitled document"


def _summary_from_doc_points(points: Optional[List[str]]) -> Optional[str]:
    """Build compact card summary from extracted document paragraphs."""
    if not points:
        return None

    merged = re.sub(r"\s+", " ", " ".join(points)).strip()
    if not merged:
        return None

    if len(merged) <= 320:
        return merged
    return f"{merged[:317].rstrip()}..."


def _build_text_from_doc_points(points: Optional[List[str]]) -> str:
    """Join extracted chunks into one deterministic text block."""
    if not points:
        return ""

    chunks = [str(item or "").strip() for item in points]
    chunks = [item for item in chunks if item]
    return "\n\n".join(chunks)


def _looks_like_fallback_card(card: Dict[str, Any], fallback_title: str) -> bool:
    """Detect cards likely created from fallback path/title summary logic."""
    title = re.sub(r"\s+", " ", str(card.get("title") or "")).strip().lower()
    summary = re.sub(
        r"\s+",
        " ",
        str(card.get("short_description") or ""),
    ).strip()
    fallback = re.sub(r"\s+", " ", str(fallback_title or "")).strip().lower()

    if not title or not summary:
        return True
    if fallback and title == fallback:
        return True
    return False


async def _extract_archive_card_payload(
    llm_helper: LLMHelper,
    file_path: Path,
    source_ref: str,
) -> Dict[str, Any]:
    """Extract archive card payload via LLM with deterministic fallback."""
    fallback_title = _title_from_document_path(file_path)
    fallback_payload: Dict[str, Any] = {
        "title": fallback_title,
        "short_description": None,
        "source": source_ref,
        "status": "pending",
    }

    doc_points = await llm_helper.get_doc_data(str(file_path))
    if not doc_points:
        return fallback_payload

    full_text = _build_text_from_doc_points(doc_points)
    if not full_text:
        fallback_payload["short_description"] = _summary_from_doc_points(doc_points)
        return fallback_payload

    extracted = await llm_helper.extract_document_card(
        text=full_text,
        source_hint=source_ref,
    )
    if not extracted:
        fallback_payload["short_description"] = _summary_from_doc_points(doc_points)
        return fallback_payload

    extracted["title"] = str(extracted.get("title") or fallback_title).strip() or fallback_title
    extracted["short_description"] = (
        str(extracted.get("short_description") or "").strip()
        or _summary_from_doc_points(doc_points)
    )
    extracted["source"] = source_ref

    status_value = str(extracted.get("status") or "").strip().lower()
    if status_value not in {"verified", "pending", "draft"}:
        status_value = "pending"
    extracted["status"] = status_value
    return extracted


def _build_archive_sync_passes(
    files: List[Path],
    sync_mode: ArchiveSyncMode,
) -> List[List[Path]]:
    """Build ordered document passes for selected initialization mode."""
    if sync_mode == "forward_backward":
        return [files, list(reversed(files))]

    if sync_mode == "backward":
        return [list(reversed(files))]

    return [files]


async def _sync_archive_cards_from_documents_with_mode(
    sync_mode: ArchiveSyncMode,
    lang: LangCode,
    only_uninitialized: bool = False,
) -> Dict[str, Any]:
    """Run archive sync with selectable pass direction.

    When only_uninitialized=True, only documents that have no stored card are
    initialized. Existing cards are skipped.
    """
    async with _archive_sync_lock:
        repository = get_gallery_repository()
        llm_helper = get_llm_helper()
        graph_searcher = ArchiveGraphSearcher()
        files = _iter_documents_for_archive()
        passes = _build_archive_sync_passes(files, sync_mode)

        created_cards = 0
        graph_triplets_upserted = 0
        processed_documents = 0
        text_cache: Dict[str, Optional[str]] = {}

        for batch in passes:
            for file_path in batch:
                processed_documents += 1

                try:
                    file_bytes = file_path.read_bytes()
                except OSError as exc:
                    logger.warning(
                        "Skipping document during archive sync: %s (%s)",
                        file_path,
                        exc,
                    )
                    continue

                content_hash = hashlib.sha256(file_bytes).hexdigest()
                source_ref = _to_documents_source_ref(file_path)
                fallback_title = _title_from_document_path(file_path)

                existing_by_hash = repository.get_document_card_by_content_hash(
                    content_hash,
                )
                if existing_by_hash is not None:
                    if only_uninitialized:
                        continue

                    should_enrich = content_hash not in _archive_ai_checked_hashes
                    if should_enrich and _looks_like_fallback_card(
                        existing_by_hash,
                        fallback_title,
                    ):
                        try:
                            ai_payload = await _extract_archive_card_payload(
                                llm_helper=llm_helper,
                                file_path=file_path,
                                source_ref=source_ref,
                            )
                            updates = {
                                "title": ai_payload.get("title")
                                or existing_by_hash.get("title")
                                or fallback_title,
                                "short_description": ai_payload.get(
                                    "short_description"
                                )
                                or existing_by_hash.get("short_description"),
                                "source": source_ref,
                                "status": ai_payload.get("status")
                                or existing_by_hash.get("status")
                                or "pending",
                            }
                            repository.update_document_card(
                                existing_by_hash.get("id"),
                                updates,
                            )
                        except Exception as exc:  # pragma: no cover
                            logger.warning(
                                "AI enrichment skipped for archive card: %s (%s)",
                                file_path,
                                exc,
                            )

                    _archive_ai_checked_hashes.add(content_hash)
                else:
                    existing = repository.get_document_card_by_title_and_source(
                        fallback_title,
                        source_ref,
                    )
                    if existing is not None:
                        repository.set_content_hash_if_missing(
                            existing.get("id"),
                            content_hash,
                        )
                        _archive_ai_checked_hashes.add(content_hash)

                        if only_uninitialized:
                            continue
                    else:
                        payload = await _extract_archive_card_payload(
                            llm_helper=llm_helper,
                            file_path=file_path,
                            source_ref=source_ref,
                        )
                        payload["content_hash"] = content_hash
                        repository.add_document_card(payload)
                        _archive_ai_checked_hashes.add(content_hash)
                        created_cards += 1

                cache_key = file_path.as_posix()
                if cache_key not in text_cache:
                    doc_data = await llm_helper.get_doc_data(str(file_path))
                    text_cache[cache_key] = _build_text_from_doc_points(doc_data)

                full_text = (text_cache.get(cache_key) or "").strip()
                if not full_text:
                    continue

                try:
                    triplets = await _extract_text_triplets(
                        text=full_text,
                        source_ref=source_ref,
                        lang=lang,
                    )
                except Exception as exc:  # pragma: no cover - defensive path
                    logger.warning(
                        "Triplet extraction skipped for %s (%s)",
                        file_path,
                        exc,
                    )
                    continue

                if not triplets:
                    continue

                graph_triplets_upserted += int(
                    graph_searcher.upsert_triplets(triplets),
                )

        result = {
            "mode": sync_mode,
            "passes": len(passes),
            "unique_documents": len(files),
            "processed_documents": processed_documents,
            "created_cards": created_cards,
            "graph_triplets_upserted": graph_triplets_upserted,
        }

        logger.info(
            "Archive initialization completed: mode=%s passes=%s "
            "unique_documents=%s processed_documents=%s created_cards=%s "
            "graph_triplets_upserted=%s",
            sync_mode,
            result["passes"],
            result["unique_documents"],
            result["processed_documents"],
            result["created_cards"],
            result["graph_triplets_upserted"],
        )
        return result


async def _auto_initialize_uninitialized_documents() -> None:
    """Initialize documents/ files that still do not have archive cards."""
    try:
        result = await _sync_archive_cards_from_documents_with_mode(
            sync_mode="forward",
            lang="ru",
            only_uninitialized=True,
        )
        logger.info(
            "Auto sync for uninitialized documents: unique=%s processed=%s "
            "created=%s triplets=%s",
            result["unique_documents"],
            result["processed_documents"],
            result["created_cards"],
            result["graph_triplets_upserted"],
        )
    except Exception as exc:  # pragma: no cover - startup guard
        logger.warning("Automatic archive sync skipped: %s", exc)


@app.on_event("startup")
async def startup_archive_auto_initialization() -> None:
    """Auto-initialize only new documents from documents/ on service start."""
    await _auto_initialize_uninitialized_documents()


class QueryRequest(BaseModel):
    """Request body for a plain-text query."""

    query: str = Field(
        ...,
        min_length=1,
        max_length=4096,
        description="Вопрос пользователя.",
        examples=["Какие права имеет работник при увольнении?"],
    )
    type: SearchMode = Field(
        default="llm",
        description=(
            "Режим поиска: "
            "**llm** — основной режим, "
            "**search** — только графовый поиск."
        ),
    )
    lang: LangCode = Field(
        default="ru",
        description="Язык ответа: **ru** — русский, **kg** — кыргызский.",
    )
    previous_response_id: Optional[str] = Field(
        default=None,
        description=(
            "ID предыдущего ответа (из поля response_id) для продолжения "
            "диалога. Используйте для передачи истории чата."
        ),
        examples=["resp_abc123"],
    )


class DocQueryRequest(BaseModel):
    """Request body for a document query."""

    query: str = Field(
        ...,
        min_length=1,
        max_length=4096,
        description="Вопрос о документе.",
    )
    file_url: str = Field(
        ...,
        description="Ссылка или локальный путь к документу.",
    )
    type: Literal["llm"] = Field(
        default="llm",
        description="Режим анализа: **llm**.",
    )
    lang: LangCode = Field(default="ru", description="Язык ответа.")
    previous_response_id: Optional[str] = Field(
        default=None,
        description="ID предыдущего ответа для продолжения диалога.",
    )


class ImageQueryRequest(BaseModel):
    """Request body for an image query."""

    query: str = Field(
        ...,
        min_length=1,
        max_length=4096,
        description="Вопрос об изображении документа.",
    )
    image_url: str = Field(
        ...,
        description="Прямая ссылка или локальный путь к изображению.",
    )
    type: Literal["llm"] = Field(
        default="llm",
        description="Режим анализа: **llm**.",
    )
    lang: LangCode = Field(default="ru", description="Язык ответа.")
    previous_response_id: Optional[str] = Field(
        default=None,
        description="ID предыдущего ответа для продолжения диалога.",
    )


class RAGResponse(BaseModel):
    """Unified response body for all query endpoints."""

    response: str = Field(description="Сгенерированный ответ или результаты поиска.")
    response_id: Optional[str] = Field(
        default=None,
        description=(
            "ID ответа (OpenAI Responses API). Передайте в следующем запросе "
            "как previous_response_id для продолжения диалога. "
            "Равен null в режиме search."
        ),
    )
    mode: str = Field(description="Использованный режим поиска.")
    lang: str = Field(description="Язык ответа.")


class HealthResponse(BaseModel):
    """Health check response."""

    status: str = "ok"


class GalleryDocumentCard(BaseModel):
    """Universal gallery card for any document type."""

    id: int
    title: str
    short_description: Optional[str] = None
    source: Optional[str] = None
    status: str = "pending"


class AbstractRelationItem(BaseModel):
    """Abstract graph relation template summary."""

    object: str
    relation_type: str
    subject: str
    support: int = 0


class ConcreteRelationItem(BaseModel):
    """Concrete relation linked to a gallery card source."""

    object_name: str
    relation: str
    relation_type: str
    subject_name: str
    object_type: str = "entity"
    subject_type: str = "entity"
    sources: List[str] = Field(default_factory=list)
    confidence: Optional[float] = None
    evidence: Optional[str] = None


class GalleryCardDetailsResponse(BaseModel):
    """Detailed graph payload for one gallery card."""

    card: GalleryDocumentCard
    abstract_relations: List[AbstractRelationItem] = Field(default_factory=list)
    object_names: List[str] = Field(default_factory=list)
    subject_names: List[str] = Field(default_factory=list)
    relations: List[ConcreteRelationItem] = Field(default_factory=list)
    total_relations: int = 0


class GalleryCardUploadResponse(BaseModel):
    """Response body for uploaded/ingested gallery card."""

    card: GalleryDocumentCard
    graph_triplets_upserted: int
    source_file: Optional[str] = None
    stored_in: str = Field(
        default="sqlite",
        description="Storage type for gallery card records.",
    )


class GalleryCardsResponse(BaseModel):
    """Paginated list of gallery cards."""

    cards: List[GalleryDocumentCard]
    total: int = 0
    limit: int = 0
    offset: int = 0


class GalleryCardCreateRequest(BaseModel):
    """Manual gallery card creation payload."""

    title: str = Field(..., min_length=1, max_length=512)
    short_description: Optional[str] = None
    source: Optional[str] = None
    status: Optional[str] = "pending"


class GalleryCardUpdateRequest(BaseModel):
    """Manual gallery card update payload."""

    title: Optional[str] = None
    short_description: Optional[str] = None
    source: Optional[str] = None
    status: Optional[str] = None


class GalleryTextIngestRequest(BaseModel):
    """Payload for adding memory from raw text content."""

    text: str = Field(..., min_length=1, max_length=200_000)
    title: Optional[str] = Field(default=None, max_length=512)
    source: Optional[str] = Field(default=None, max_length=1024)
    lang: LangCode = Field(default="ru")


class ArchiveInitializationRequest(BaseModel):
    """Payload for manual archive initialization from documents/."""

    mode: ArchiveSyncMode = Field(default="backward")
    lang: LangCode = Field(default="ru")


class ArchiveInitializationResponse(BaseModel):
    """Result summary for archive initialization run."""

    mode: ArchiveSyncMode
    passes: int
    unique_documents: int
    processed_documents: int
    created_cards: int
    graph_triplets_upserted: int


class GraphVisualizationNode(BaseModel):
    """Single graph node for frontend visualization."""

    id: str
    label: str
    type: str = "entity"


class GraphVisualizationEdge(BaseModel):
    """Single graph edge for frontend visualization."""

    source: str
    target: str
    relation: str = "HAS_RELATION"
    relation_type: str
    object_name: str
    subject_name: str
    object_type: str = "entity"
    subject_type: str = "entity"
    sources: List[str] = Field(default_factory=list)
    confidence: Optional[float] = None
    evidence: Optional[str] = None


class GraphVisualizationResponse(BaseModel):
    """Payload used by graph visualization widgets."""

    nodes: List[GraphVisualizationNode]
    edges: List[GraphVisualizationEdge]
    total_edges: int
    limit: int
    offset: int
    search: Optional[str] = None
    entity_name: Optional[str] = None
    relation_type: Optional[str] = None


def _document_card_to_triplets(card: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Convert universal gallery card into deterministic fallback triplets."""
    title = str(card.get("title") or "").strip()
    if not title:
        return []

    source_ref = str(card.get("source") or "gallery-card").strip() or "gallery-card"
    triplets: List[Dict[str, Any]] = []

    summary = str(card.get("short_description") or "").strip()
    if summary:
        triplets.append(
            {
                "object": "document",
                "object_name": title,
                "relation": "HAS_RELATION",
                "relation_type": "short description",
                "subject": "text",
                "subject_name": summary,
                "source_file": source_ref,
                "evidence": summary[:180],
            }
        )

    status_value = str(card.get("status") or "").strip()
    if status_value:
        triplets.append(
            {
                "object": "document",
                "object_name": title,
                "relation": "HAS_RELATION",
                "relation_type": "record status",
                "subject": "status",
                "subject_name": status_value,
                "source_file": source_ref,
            }
        )

    return triplets


async def _extract_text_triplets(
    text: str,
    source_ref: str,
    lang: LangCode,
) -> List[Any]:
    """Extract graph triplets from text for memory ingestion."""
    safe_text = (text or "").strip()
    if not safe_text:
        return []

    triplets = await get_llm_helper().extract_triplets(
        text=safe_text,
        max_triplets=80,
        lang=lang,
        source_file=source_ref,
    )
    if not triplets:
        return []
    return list(triplets)


# ---------------------------------------------------------------------------
# SSE helpers
# ---------------------------------------------------------------------------

async def _to_sse(gen: AsyncGenerator[dict, None]) -> AsyncGenerator[str, None]:
    """
    Wrap a dict-yielding async generator into SSE format.

    Each event is serialised as::

        data: {"type": "delta", "content": "..."}

        data: {"type": "done",  "response_id": "resp_xxx"}

    Delta events are emitted character-by-character to provide
    a typewriter-like streaming experience on the client side.
    An 'error' event is also forwarded as-is so the client can handle it.
    """
    async for chunk in gen:
        if chunk.get("type") == "delta":
            content = chunk.get("content")
            if isinstance(content, str) and content:
                for char in content:
                    yield f"data: {json.dumps({'type': 'delta', 'content': char}, ensure_ascii=False)}\n\n"
                continue

        yield f"data: {json.dumps(chunk, ensure_ascii=False)}\n\n"


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@app.get(
    "/health",
    response_model=HealthResponse,
    summary="Проверка доступности сервиса",
    tags=["System"],
)
async def health() -> HealthResponse:
    """Return 200 OK when the service is running."""
    return HealthResponse(status="ok")


@app.get(
    "/v1/graph/visualization",
    response_model=GraphVisualizationResponse,
    summary="Данные графа для визуализации",
    tags=["Graph"],
    status_code=status.HTTP_200_OK,
)
async def graph_visualization(
    limit: int = 500,
    offset: int = 0,
    search: str = "",
    entity_name: str = "",
    relation_type: str = "",
) -> GraphVisualizationResponse:
    """
    Return nodes and edges for graph visualization.

    Edge format is aligned with triplet view:
    object_name -> relation_type -> subject_name.
    """
    if limit < 1 or limit > 5000:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="limit must be in range 1..5000",
        )
    if offset < 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="offset must be >= 0",
        )

    payload = ArchiveGraphSearcher().get_visualization_data(
        limit=limit,
        offset=offset,
        search=search,
        entity_name=entity_name,
        relation_type=relation_type,
    )
    return GraphVisualizationResponse(**payload)


@app.post(
    "/v1/query/stream",
    summary="Текстовый запрос — стриминг (SSE)",
    tags=["Streaming"],
    response_class=StreamingResponse,
    responses={
        200: {
            "description": "Server-Sent Events stream",
            "content": {"text/event-stream": {}},
        }
    },
)
async def query_text_stream(req: QueryRequest) -> StreamingResponse:
    """
    Потоковая передача ответа посимвольно (Server-Sent Events).

    Формат каждого события:

        data: {"type": "delta",  "content": "<символ>"}\n\n
        data: {"type": "done",   "response_id": "<id>"}\n\n
        data: {"type": "error",  "message": "<текст>"}\n\n

    Для продолжения диалога сохраните `response_id` из события `done`
    и передайте его в следующем запросе как `previous_response_id`.
    """
    logger.info(
        "POST /v1/query/stream type=%s lang=%s prev=%s",
        req.type,
        req.lang,
        req.previous_response_id,
    )
    gen = get_searcher().stream_response_text(
        query=req.query,
        type=req.type,
        lang=req.lang,
        previous_response_id=req.previous_response_id,
    )
    return StreamingResponse(
        _to_sse(gen),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.post(
    "/v1/query",
    response_model=RAGResponse,
    summary="Текстовый запрос",
    tags=["Query"],
    status_code=status.HTTP_200_OK,
)
async def query_text(req: QueryRequest) -> RAGResponse:
    """
    Обработка текстового вопроса.

        - **llm** — основной режим: LLM генерирует минимально достаточный
            список поисковых запросов, затем выполняется retrieval и ответ.
        - **search** — возвращает найденные архивные связи без LLM-ответа.

    Для продолжения диалога передайте `previous_response_id` из предыдущего ответа.
    """
    logger.info(
        "POST /v1/query type=%s lang=%s prev=%s",
        req.type,
        req.lang,
        req.previous_response_id,
    )

    text, response_id = await get_searcher().get_response_text(
        query=req.query,
        type=req.type,
        lang=req.lang,
        previous_response_id=req.previous_response_id,
    )

    if not text:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Не удалось получить ответ. Попробуйте переформулировать вопрос.",
        )

    return RAGResponse(
        response=text,
        response_id=response_id,
        mode=req.type,
        lang=req.lang,
    )


@app.post(
    "/v1/query/doc/stream",
    summary="Анализ PDF-документа — стриминг (SSE)",
    tags=["Streaming"],
    response_class=StreamingResponse,
    responses={
        200: {
            "description": "Server-Sent Events stream",
            "content": {"text/event-stream": {}},
        }
    },
)
async def query_doc_stream(req: DocQueryRequest) -> StreamingResponse:
    """
    Потоковый анализ PDF-документа (SSE).

    Этапы извлечения текста и графового поиска выполняются синхронно.
    Как только контекст собран — ответ LLM стримится посимвольно.
    """
    logger.info(
        "POST /v1/query/doc/stream type=%s lang=%s prev=%s",
        req.type,
        req.lang,
        req.previous_response_id,
    )
    gen = get_searcher().stream_response_from_doc_text(
        query=req.query,
        file_url=req.file_url,
        type=req.type,
        lang=req.lang,
        previous_response_id=req.previous_response_id,
    )
    return StreamingResponse(
        _to_sse(gen),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.post(
    "/v1/query/doc",
    response_model=RAGResponse,
    summary="Анализ PDF-документа",
    tags=["Query"],
    status_code=status.HTTP_200_OK,
)
async def query_doc(req: DocQueryRequest) -> RAGResponse:
    """
    Анализ PDF-документа по прямой ссылке.

    Система извлекает текст документа, ищет релевантные архивные факты и
    формирует итоговый ответ с опорой на графовые связи.

    Для продолжения диалога передайте `previous_response_id`.
    """
    logger.info(
        "POST /v1/query/doc type=%s lang=%s prev=%s",
        req.type,
        req.lang,
        req.previous_response_id,
    )

    text, response_id = await get_searcher().get_response_from_doc_text(
        query=req.query,
        file_url=req.file_url,
        type=req.type,
        lang=req.lang,
        previous_response_id=req.previous_response_id,
    )

    if not text:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Не удалось обработать документ или получить ответ.",
        )

    return RAGResponse(
        response=text,
        response_id=response_id,
        mode=req.type,
        lang=req.lang,
    )


@app.post(
    "/v1/query/image/stream",
    summary="Анализ изображения документа — стриминг (SSE)",
    tags=["Streaming"],
    response_class=StreamingResponse,
    responses={
        200: {
            "description": "Server-Sent Events stream",
            "content": {"text/event-stream": {}},
        }
    },
)
async def query_image_stream(req: ImageQueryRequest) -> StreamingResponse:
    """
    Потоковый анализ скана / скриншота документа (SSE).

    Этапы извлечения текста из изображения и графового поиска выполняются
    синхронно. Ответ LLM стримится посимвольно.
    """
    logger.info(
        "POST /v1/query/image/stream type=%s lang=%s prev=%s",
        req.type,
        req.lang,
        req.previous_response_id,
    )
    gen = get_searcher().stream_response_from_image_text(
        query=req.query,
        image_url=req.image_url,
        type=req.type,
        lang=req.lang,
        previous_response_id=req.previous_response_id,
    )
    return StreamingResponse(
        _to_sse(gen),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.post(
    "/v1/query/image",
    response_model=RAGResponse,
    summary="Анализ изображения документа",
    tags=["Query"],
    status_code=status.HTTP_200_OK,
)
async def query_image(req: ImageQueryRequest) -> RAGResponse:
    """
    Анализ скана / скриншота документа по прямой ссылке на изображение.

    Система извлекает текст из изображения, ищет релевантные архивные факты и
    формирует итоговый ответ с опорой на графовые связи.

    Для продолжения диалога передайте `previous_response_id`.
    """
    logger.info(
        "POST /v1/query/image type=%s lang=%s prev=%s",
        req.type,
        req.lang,
        req.previous_response_id,
    )

    text, response_id = await get_searcher().get_response_from_image_text(
        query=req.query,
        image_url=req.image_url,
        type=req.type,
        lang=req.lang,
        previous_response_id=req.previous_response_id,
    )

    if not text:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Не удалось обработать изображение или получить ответ.",
        )

    return RAGResponse(
        response=text,
        response_id=response_id,
        mode=req.type,
        lang=req.lang,
    )


@app.get(
    "/v1/gallery/cards",
    response_model=GalleryCardsResponse,
    summary="Список универсальных карточек архива",
    tags=["Gallery"],
    status_code=status.HTTP_200_OK,
)
async def list_gallery_cards(
    limit: int = 100,
    offset: int = 0,
    search: str = "",
) -> GalleryCardsResponse:
    """Return paginated document cards from local SQLite database."""
    repository = get_gallery_repository()
    cards = repository.list_document_cards(
        limit=limit,
        offset=offset,
        search=search,
    )
    total = repository.count_document_cards(search=search)

    return GalleryCardsResponse(
        cards=[GalleryDocumentCard(**item) for item in cards],
        total=total,
        limit=max(1, min(int(limit), 500)),
        offset=max(0, int(offset)),
    )


@app.post(
    "/v1/gallery/initialize",
    response_model=ArchiveInitializationResponse,
    summary="Ручная реинициализация архива из documents/",
    tags=["Gallery"],
    status_code=status.HTTP_200_OK,
)
async def initialize_archive(
    req: ArchiveInitializationRequest,
) -> ArchiveInitializationResponse:
    """Run manual archive reinitialization with selected pass direction."""
    result = await _sync_archive_cards_from_documents_with_mode(
        sync_mode=req.mode,
        lang=req.lang,
    )
    return ArchiveInitializationResponse(**result)


@app.get(
    "/v1/gallery/cards/{card_id}",
    response_model=GalleryDocumentCard,
    summary="Карточка галереи по id",
    tags=["Gallery"],
    status_code=status.HTTP_200_OK,
)
async def get_gallery_card(card_id: int) -> GalleryDocumentCard:
    """Return one gallery card by identifier."""
    card = get_gallery_repository().get_document_card(card_id)
    if card is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Gallery card not found.",
        )
    return GalleryDocumentCard(**card)


@app.get(
    "/v1/gallery/cards/{card_id}/details",
    response_model=GalleryCardDetailsResponse,
    summary="Детали карточки с графовыми связями",
    tags=["Gallery"],
    status_code=status.HTTP_200_OK,
)
async def get_gallery_card_details(
    card_id: int,
    relation_limit: int = 2000,
) -> GalleryCardDetailsResponse:
    """Return universal card details including abstract and concrete relations."""
    card = get_gallery_repository().get_document_card(card_id)
    if card is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Gallery card not found.",
        )

    source_ref = str(card.get("source") or "").strip()
    if not source_ref:
        return GalleryCardDetailsResponse(
            card=GalleryDocumentCard(**card),
            abstract_relations=[],
            object_names=[],
            subject_names=[],
            relations=[],
            total_relations=0,
        )

    details = ArchiveGraphSearcher().get_source_graph_details(
        source=source_ref,
        limit=max(1, min(int(relation_limit), 5000)),
    )
    return GalleryCardDetailsResponse(
        card=GalleryDocumentCard(**card),
        abstract_relations=details.get("abstract_relations", []),
        object_names=details.get("object_names", []),
        subject_names=details.get("subject_names", []),
        relations=details.get("relations", []),
        total_relations=int(details.get("total_relations") or 0),
    )


@app.post(
    "/v1/gallery/cards",
    response_model=GalleryCardUploadResponse,
    summary="Добавление карточки вручную",
    tags=["Gallery"],
    status_code=status.HTTP_200_OK,
)
async def create_gallery_card(
    req: GalleryCardCreateRequest,
) -> GalleryCardUploadResponse:
    """Create universal gallery card from JSON payload."""
    repository = get_gallery_repository()
    saved_card = repository.add_document_card(
        req.model_dump(exclude_none=True),
    )
    triplets = _document_card_to_triplets(saved_card)
    graph_upserted = ArchiveGraphSearcher().upsert_triplets(triplets)
    upserted_count = (
        int(graph_upserted.get("upserted", 0))
        if isinstance(graph_upserted, dict)
        else int(graph_upserted or 0)
    )

    return GalleryCardUploadResponse(
        card=GalleryDocumentCard(**saved_card),
        graph_triplets_upserted=upserted_count,
        source_file=saved_card.get("source"),
    )


@app.put(
    "/v1/gallery/cards/{card_id}",
    response_model=GalleryCardUploadResponse,
    summary="Обновление карточки галереи",
    tags=["Gallery"],
    status_code=status.HTTP_200_OK,
)
async def update_gallery_card(
    card_id: int,
    req: GalleryCardUpdateRequest,
) -> GalleryCardUploadResponse:
    """Update universal gallery card by id and refresh fallback triplets."""
    updates = req.model_dump(exclude_none=True)
    if not updates:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="At least one field is required for update.",
        )

    updated_card = get_gallery_repository().update_document_card(card_id, updates)
    if updated_card is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Gallery card not found.",
        )

    triplets = _document_card_to_triplets(updated_card)
    graph_upserted = ArchiveGraphSearcher().upsert_triplets(triplets)
    upserted_count = (
        int(graph_upserted.get("upserted", 0))
        if isinstance(graph_upserted, dict)
        else int(graph_upserted or 0)
    )
    return GalleryCardUploadResponse(
        card=GalleryDocumentCard(**updated_card),
        graph_triplets_upserted=upserted_count,
        source_file=updated_card.get("source"),
    )


@app.post(
    "/v1/gallery/cards/upload",
    response_model=GalleryCardUploadResponse,
    summary="Добавление карточки из файла",
    tags=["Gallery"],
    status_code=status.HTTP_200_OK,
)
async def upload_gallery_card(
    file: UploadFile = File(...),
    lang: LangCode = "ru",
) -> GalleryCardUploadResponse:
    """
    Upload one file, save it under documents/, extract a universal card,
    and upsert graph memory triplets.
    """
    original_name = (file.filename or "uploaded.txt").strip() or "uploaded.txt"
    suffix = Path(original_name).suffix.lower() or ".txt"

    if suffix not in SUPPORTED_CARD_UPLOAD_SUFFIXES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=(
                "Unsupported file type. Allowed: .txt, .md, .markdown, "
                ".pdf, .docx"
            ),
        )

    file_bytes = await file.read()
    if not file_bytes:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Uploaded file is empty.",
        )

    content_hash = hashlib.sha256(file_bytes).hexdigest()
    repository = get_gallery_repository()

    existing_by_hash = repository.get_document_card_by_content_hash(content_hash)
    if existing_by_hash is not None:
        logger.info(
            "Duplicate upload detected by content hash: %s",
            original_name,
        )
        return GalleryCardUploadResponse(
            card=GalleryDocumentCard(**existing_by_hash),
            graph_triplets_upserted=0,
            source_file=existing_by_hash.get("source"),
        )

    try:
        stored_path, source_ref = _persist_uploaded_file(original_name, file_bytes)

        llm_helper = get_llm_helper()
        doc_data = await llm_helper.get_doc_data(str(stored_path))
        if not doc_data:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Failed to extract text from uploaded file.",
            )

        full_text = "\n\n".join(doc_data)

        extracted_card = await llm_helper.extract_document_card(
            text=full_text,
            lang=lang,
            source_hint=source_ref,
        )
        if not extracted_card:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Failed to extract structured document card from file.",
            )

        extracted_card["source"] = source_ref
        extracted_card["content_hash"] = content_hash
        existing_by_name_source = repository.get_document_card_by_title_and_source(
            extracted_card.get("title"),
            extracted_card.get("source"),
        )
        if existing_by_name_source is not None:
            repository.set_content_hash_if_missing(
                existing_by_name_source.get("id"),
                content_hash,
            )
            logger.info(
                "Duplicate upload detected by name+source: %s",
                original_name,
            )
            return GalleryCardUploadResponse(
                card=GalleryDocumentCard(**existing_by_name_source),
                graph_triplets_upserted=0,
                source_file=existing_by_name_source.get("source"),
            )

        saved_card = repository.add_document_card(extracted_card)
        triplets = await _extract_text_triplets(
            text=full_text,
            source_ref=source_ref,
            lang=lang,
        )
        if not triplets:
            triplets = _document_card_to_triplets(saved_card)

        graph_upserted = ArchiveGraphSearcher().upsert_triplets(triplets)
        upserted_count = (
            int(graph_upserted.get("upserted", 0))
            if isinstance(graph_upserted, dict)
            else int(graph_upserted or 0)
        )

        return GalleryCardUploadResponse(
            card=GalleryDocumentCard(**saved_card),
            graph_triplets_upserted=upserted_count,
            source_file=source_ref,
        )
    finally:
        await file.close()


@app.post(
    "/v1/gallery/cards/text",
    response_model=GalleryCardUploadResponse,
    summary="Добавление карточки в память из текста",
    tags=["Gallery"],
    status_code=status.HTTP_200_OK,
)
async def upload_gallery_card_text(
    req: GalleryTextIngestRequest,
) -> GalleryCardUploadResponse:
    """
    Add memory card from raw text.

    The input text is persisted as .txt under documents/ and then used as a
    source for extracted graph triplets.
    """
    raw_text = (req.text or "").strip()
    if not raw_text:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Text payload is empty.",
        )

    content_hash = hashlib.sha256(raw_text.encode("utf-8")).hexdigest()
    repository = get_gallery_repository()

    existing_by_hash = repository.get_document_card_by_content_hash(content_hash)
    if existing_by_hash is not None:
        return GalleryCardUploadResponse(
            card=GalleryDocumentCard(**existing_by_hash),
            graph_triplets_upserted=0,
            source_file=existing_by_hash.get("source"),
        )

    _, source_ref = _persist_text_as_document(raw_text, req.title)
    llm_helper = get_llm_helper()

    extracted_card = await llm_helper.extract_document_card(
        text=raw_text,
        lang=req.lang,
        source_hint=source_ref,
    )
    if not extracted_card:
        fallback_title = (req.title or "").strip() or "Text note"
        extracted_card = {
            "title": fallback_title,
            "short_description": raw_text[:320],
            "source": source_ref,
            "status": "pending",
        }

    if req.title and req.title.strip():
        extracted_card["title"] = req.title.strip()

    extracted_card["source"] = source_ref
    extracted_card["content_hash"] = content_hash

    existing_by_title_source = repository.get_document_card_by_title_and_source(
        extracted_card.get("title"),
        source_ref,
    )
    if existing_by_title_source is not None:
        repository.set_content_hash_if_missing(
            existing_by_title_source.get("id"),
            content_hash,
        )
        return GalleryCardUploadResponse(
            card=GalleryDocumentCard(**existing_by_title_source),
            graph_triplets_upserted=0,
            source_file=source_ref,
        )

    saved_card = repository.add_document_card(extracted_card)
    triplets = await _extract_text_triplets(
        text=raw_text,
        source_ref=source_ref,
        lang=req.lang,
    )
    if not triplets:
        triplets = _document_card_to_triplets(saved_card)

    graph_upserted = ArchiveGraphSearcher().upsert_triplets(triplets)
    upserted_count = (
        int(graph_upserted.get("upserted", 0))
        if isinstance(graph_upserted, dict)
        else int(graph_upserted or 0)
    )
    return GalleryCardUploadResponse(
        card=GalleryDocumentCard(**saved_card),
        graph_triplets_upserted=upserted_count,
        source_file=source_ref,
    )
