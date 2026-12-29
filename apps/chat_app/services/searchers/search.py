"""
Minimal ArchiveGPTSearch implementation.

The full upstream project includes a heavy GraphRAG pipeline. In this repo we
already have a working answer path via `graph_engine.run_query` used by Django.
To keep the FastAPI server (`run_api.py`) runnable, we implement the subset of
methods used by `api/app.py`.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any, AsyncGenerator, Literal, Optional, Tuple
from uuid import uuid4

from graph_engine import run_query
from aitools.llm import LLMHelper

SearchMode = Literal["llm", "search"]
LangCode = Literal["ru", "kg"]

_llm_helper: Optional[LLMHelper] = None

logger = logging.getLogger(__name__)


def _get_llm_helper() -> Optional[LLMHelper]:
    global _llm_helper
    if _llm_helper is not None:
        return _llm_helper
    try:
        _llm_helper = LLMHelper()
        return _llm_helper
    except Exception as exc:
        # LLM is optional; caller will fall back to retrieval-only result.
        logger.warning("LLMHelper init failed; falling back. error=%s", exc)
        return None


class ArchiveGPTSearch:
    def __init__(self, top_k: int = 3, n_llm_questions: int = 10) -> None:
        self.top_k = top_k
        self.n_llm_questions = n_llm_questions

    async def get_response_text(
        self,
        query: str,
        type: SearchMode = "llm",
        lang: LangCode = "ru",
        previous_response_id: Optional[str] = None,
    ) -> Tuple[str, str]:
        # run_query is sync; wrap in thread to avoid blocking event loop.
        text = await asyncio.to_thread(run_query, query)
        normalized = str(text or "").strip()

        # IMPORTANT: must be unique per new conversation; otherwise different users
        # will share the same backend conversation/thread state.
        response_id = previous_response_id or f"resp_{uuid4().hex}"

        # If retrieval returned nothing, fall back to a direct LLM answer.
        if not normalized or normalized.lower().startswith("ничего не найдено"):
            helper = _get_llm_helper()
            if helper is not None:
                llm_text, llm_rid = await helper.get_llm_direct_response(
                    user_query=query,
                    lang=lang,
                    previous_response_id=response_id,
                )
                if llm_text:
                    return llm_text, llm_rid or response_id
                logger.warning("LLM direct response returned empty text; falling back.")
                # Provide a user-visible hint instead of a silent empty/placeholder result.
                if lang == "kg":
                    return (
                        "Азыр LLM жооп бере албай жатат (API ачкычы жок же туура эмес). "
                        "`.env` файлына жарактуу GROQ ачкычын `OPENAI_API_KEY` катары коюп, "
                        "FastAPI’ди кайра иштетиңиз.",
                        response_id,
                    )
                return (
                    "Сейчас LLM не может ответить (нет или неверный API ключ). "
                    "Добавьте валидный GROQ ключ как `OPENAI_API_KEY` в `.env` и перезапустите FastAPI.",
                    response_id,
                )

        return normalized, response_id

    def stream_response_text(
        self,
        query: str,
        type: SearchMode = "llm",
        lang: LangCode = "ru",
        previous_response_id: Optional[str] = None,
    ) -> AsyncGenerator[dict[str, Any], None]:
        async def gen() -> AsyncGenerator[dict[str, Any], None]:
            text, rid = await self.get_response_text(
                query=query, type=type, lang=lang, previous_response_id=previous_response_id
            )
            if not text:
                yield {"type": "error", "message": "Пустой ответ"}
                return
            for ch in text:
                yield {"type": "delta", "content": ch}
            yield {"type": "done", "response_id": rid}

        return gen()

    async def get_response_from_doc_text(
        self,
        query: str,
        file_url: str,
        type: Literal["llm"] = "llm",
        lang: LangCode = "ru",
        previous_response_id: Optional[str] = None,
    ) -> Tuple[str, str]:
        # Stub: ignore file_url, just answer by query.
        return await self.get_response_text(
            query=query, type=type, lang=lang, previous_response_id=previous_response_id
        )

    def stream_response_from_doc_text(
        self,
        query: str,
        file_url: str,
        type: Literal["llm"] = "llm",
        lang: LangCode = "ru",
        previous_response_id: Optional[str] = None,
    ) -> AsyncGenerator[dict[str, Any], None]:
        return self.stream_response_text(
            query=query, type=type, lang=lang, previous_response_id=previous_response_id
        )

    async def get_response_from_image_text(
        self,
        query: str,
        image_url: str,
        type: Literal["llm"] = "llm",
        lang: LangCode = "ru",
        previous_response_id: Optional[str] = None,
    ) -> Tuple[str, str]:
        # Stub: ignore image_url, just answer by query.
        return await self.get_response_text(
            query=query, type=type, lang=lang, previous_response_id=previous_response_id
        )

    def stream_response_from_image_text(
        self,
        query: str,
        image_url: str,
        type: Literal["llm"] = "llm",
        lang: LangCode = "ru",
        previous_response_id: Optional[str] = None,
    ) -> AsyncGenerator[dict[str, Any], None]:
        return self.stream_response_text(
            query=query, type=type, lang=lang, previous_response_id=previous_response_id
        )

