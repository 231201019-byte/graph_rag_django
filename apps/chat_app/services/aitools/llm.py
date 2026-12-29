"""
Generic LLM helper module for Azure OpenAI Responses API.

The module provides:
- Generic assistant responses (non-domain-specific)
- Structured output for RAG routing and query expansion
- Structured extraction from files/images
- Triplet extraction for knowledge graph building
- Neo4j payload and Cypher query preparation
"""

import base64
import hashlib
import logging
import mimetypes
import re
import zipfile
from pathlib import Path
from typing import Any, AsyncGenerator, Final, List, Optional, Tuple
from xml.etree import ElementTree as ET

from openai import AsyncOpenAI
from pydantic import BaseModel, Field

from confs import config


logger = logging.getLogger(__name__)


GENERIC_ASSISTANT_INSTRUCTION: Final[str] = (
    "You are a helpful assistant for a generic knowledge project. "
    "Use clear language with enough detail to be useful. "
    "Prefer structured answers (short intro + bullet points/steps). "
    "If context is provided, prioritize it and reference it explicitly. "
    "Ask 1–2 clarifying questions only if absolutely necessary."
)

QUERY_EXPANSION_INSTRUCTION: Final[str] = (
    "You expand user requests into high-quality graph retrieval queries."
)

RAG_ROUTER_INSTRUCTION: Final[str] = (
    "You decide whether external retrieval is needed and produce structured "
    "queries only when needed."
)

DATA_EXTRACTION_INSTRUCTION: Final[str] = (
    "You extract clean, structured text blocks from documents and images."
)

TRIPLET_EXTRACTION_INSTRUCTION: Final[str] = (
    "You extract factual knowledge triplets from text for a knowledge graph."
)

ABSTRACT_QUERY_RELATION_INSTRUCTION: Final[str] = (
    "You extract abstract relation templates from user requests "
    "for graph retrieval."
)

QUERY_ENTITY_EXTRACTION_INSTRUCTION: Final[str] = (
    "You extract concrete named entities from user requests "
    "for graph retrieval filtering."
)

RELATION_EXISTS_DEFAULT: Final[str] = "HAS_RELATION"

TEXT_FILE_SUFFIXES: Final[set[str]] = {
    ".txt",
    ".md",
    ".markdown",
    ".json",
    ".csv",
    ".tsv",
    ".log",
    ".rst",
    ".yaml",
    ".yml",
    ".xml",
    ".html",
    ".htm",
}

FALLBACK_NOISE_VALUES: Final[set[str]] = {
    "ДА",
    "НЕТ",
    "XX",
}

DOCX_WORD_NAMESPACE: Final[str] = (
    "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
)
PROJECT_ROOT: Final[Path] = Path(__file__).resolve().parents[2]

NEO4J_UPSERT_QUERY: Final[str] = (
    "UNWIND $rows AS row\n"
    "MERGE (s:Entity {name: row.source})\n"
    "ON CREATE SET s.type = row.source_type\n"
    "ON MATCH SET s.type = coalesce(s.type, row.source_type)\n"
    "MERGE (t:Entity {name: row.target})\n"
    "ON CREATE SET t.type = row.target_type\n"
    "ON MATCH SET t.type = coalesce(t.type, row.target_type)\n"
    "MERGE (s)-[r:RELATED_TO {relation: row.relation, "
    "relation_type: row.relation_type}]->(t)\n"
    "SET r.evidence = row.evidence,\n"
    "    r.confidence = row.confidence,\n"
    "    r.sources = CASE\n"
    "        WHEN row.source_file IS NULL OR row.source_file = ''\n"
    "            THEN coalesce(r.sources, [])\n"
    "        WHEN r.sources IS NULL THEN [row.source_file]\n"
    "        WHEN row.source_file IN r.sources THEN r.sources\n"
    "        ELSE r.sources + row.source_file\n"
    "    END"
)


class Query(BaseModel):
    """Structured item for a single search query."""

    question: str


class Queries(BaseModel):
    """Structured list of search queries."""

    questions: List[Query]


class RAGDecision(BaseModel):
    """
    Routing decision for retrieval-augmented generation.

    Attributes:
        is_rag_needed: Whether external retrieval should be performed.
        questions: Expanded queries for retrieval when needed.
    """

    is_rag_needed: bool
    questions: List[Query]


class DocumentParagraph(BaseModel):
    """Structured item for a single extracted paragraph."""

    paragraph: str


class DocumentDataExtraction(BaseModel):
    """Structured result for extracted document/image paragraphs."""

    points: List[DocumentParagraph]


class TripletExtractionClass(BaseModel):
    """
    Knowledge graph triplet in object-relation-subject format.

    Attributes:
        object: Abstract source type (example: human).
        object_name: Concrete source entity (example: Aman).
        relation: Relation existence flag (usually HAS_RELATION).
        relation_type: Semantic type of relation (example: born in).
        subject: Abstract target type (example: place).
        subject_name: Concrete target entity (example: California).
        source_file: Origin file/path where relation was extracted.
        evidence: Optional short evidence snippet from original text.
        confidence: Optional confidence score in [0, 1].
    """

    object: str = "entity"
    object_name: str = ""
    relation: str = RELATION_EXISTS_DEFAULT
    relation_type: str = ""
    subject: str = "entity"
    subject_name: str = ""
    source_file: Optional[str] = None
    evidence: Optional[str] = None
    confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0)

    @property
    def subject_type(self) -> str:
        """Compatibility alias for old subject_type field."""
        return self.object

    @property
    def object_type(self) -> str:
        """Compatibility alias for old object_type field."""
        return self.subject


class TripletExtractionClassList(BaseModel):
    """Structured list of triplets for graph ingestion."""

    triplets: List[TripletExtractionClass]


class AbstractQueryRelation(BaseModel):
    """Abstract relation template for retrieval intent parsing."""

    object: str = "entity"
    relation_type: str = "related to"
    subject: str = "entity"


class AbstractQueryRelationList(BaseModel):
    """Structured list of abstract query relation templates."""

    relations: List[AbstractQueryRelation]


class QueryEntity(BaseModel):
    """Concrete query entity used for local name matching."""

    entity_text: str
    entity_type: str = "other"


class QueryEntityList(BaseModel):
    """Structured list of concrete entities from user query."""

    entities: List[QueryEntity]


class RAGRetrievalPlan(BaseModel):
    """
    Unified retrieval plan built from a single user query parse.

    Attributes:
        is_rag_needed: Whether external retrieval should be performed.
        questions: Focused retrieval queries.
        abstract_relations: Abstract relation templates for graph retrieval.
        query_entities: Concrete entities for graph result filtering.
    """

    is_rag_needed: bool
    questions: List[Query]
    abstract_relations: List[AbstractQueryRelation] = Field(default_factory=list)
    query_entities: List[QueryEntity] = Field(default_factory=list)


class DocumentCardExtraction(BaseModel):
    """Structured universal document card extracted from source text."""

    title: str = ""
    short_description: Optional[str] = None
    source: Optional[str] = None
    status: Optional[str] = None


class LLMHelper:
    """
    Minimal helper around Azure OpenAI Responses API.

    The class is generic and not bound to any narrow domain behavior.
    """

    def __init__(self) -> None:
        """Initialize OpenAI client."""
        if not config.OPENAI_API_KEY:
            raise ValueError("OPENAI_API_KEY is not set")

        client_kwargs: dict[str, str] = {
            "api_key": config.OPENAI_API_KEY,
        }
        if config.OPENAI_BASE_URL:
            client_kwargs["base_url"] = config.OPENAI_BASE_URL

        self.nano_client = AsyncOpenAI(**client_kwargs)
        self.model_name: str = config.OPENAI_MODEL_NANO
        self._known_relation_templates: set[tuple[str, str, str]] = set()
        self._known_triplet_keys: set[tuple[str, str, str, str, str]] = set()
        self._known_triplet_sources: dict[
            tuple[str, str, str, str, str],
            set[str],
        ] = {}

    async def _parse_structured(
        self,
        *,
        instructions: str,
        input_data: Any,
        text_format: Any,
    ) -> Optional[Any]:
        """Call responses.parse and return parsed payload."""
        try:
            response = await self.nano_client.responses.parse(
                model=self.model_name,
                instructions=instructions,
                input=input_data,
                text_format=text_format,
            )
            return response.output_parsed
        except Exception as exc:
            logger.error("Structured parse error: %s", exc)
            return None

    async def _create_text_response(
        self,
        *,
        prompt: str,
        previous_response_id: Optional[str] = None,
    ) -> Tuple[Optional[str], Optional[str]]:
        """Call responses.create and return text and response id."""
        kwargs: dict = {
            "model": self.model_name,
            "instructions": GENERIC_ASSISTANT_INSTRUCTION,
            "input": prompt,
        }
        # Groq's OpenAI-compatible Responses API does not support `previous_response_id`.
        # (It returns 400: "Field 'previous_response_id' is not supported".)
        if previous_response_id and "groq.com" not in str(config.OPENAI_BASE_URL or "").lower():
            kwargs["previous_response_id"] = previous_response_id

        try:
            response = await self.nano_client.responses.create(**kwargs)
            return response.output_text, response.id
        except Exception as exc:
            logger.error("Text response error: %s", exc)
            return None, None

    async def _stream_text_response(
        self,
        *,
        prompt: str,
        previous_response_id: Optional[str] = None,
    ) -> AsyncGenerator[dict, None]:
        """Call responses.stream and yield SSE-compatible chunks."""
        kwargs: dict = {
            "model": self.model_name,
            "instructions": GENERIC_ASSISTANT_INSTRUCTION,
            "input": prompt,
        }
        # Groq's OpenAI-compatible Responses API does not support `previous_response_id`.
        if previous_response_id and "groq.com" not in str(config.OPENAI_BASE_URL or "").lower():
            kwargs["previous_response_id"] = previous_response_id

        try:
            async with self.nano_client.responses.stream(**kwargs) as stream:
                async for event in stream:
                    if event.type == "response.output_text.delta":
                        yield {"type": "delta", "content": event.delta}
                final = await stream.get_final_response()
                yield {"type": "done", "response_id": final.id}
        except Exception as exc:
            logger.error("Stream response error: %s", exc)
            yield {"type": "error", "message": str(exc)}

    @staticmethod
    def _language_hint(lang: str) -> str:
        """Return a concise language hint for prompt control."""
        hints = {
            "ru": "Respond in Russian.",
            "kg": "Respond in Kyrgyz.",
            "en": "Respond in English.",
        }
        return hints.get(lang, "Respond in the language of the user message.")

    @staticmethod
    def _extract_sources_from_path(path_value: str) -> List[str]:
        """Extract normalized source refs from formatted result path."""
        sources: List[str] = []
        for raw_line in path_value.splitlines():
            line = raw_line.strip()
            if not line.lower().startswith("source:"):
                continue

            source_ref = LLMHelper._normalize_source_ref(
                line.split(":", 1)[1].strip(),
            )
            if source_ref and source_ref not in sources:
                sources.append(source_ref)
        return sources

    @staticmethod
    def _extract_result_sources(result: Any, fallback_source: str) -> List[str]:
        """Extract source refs from retrieval payload with safe fallback."""
        extracted: List[str] = []

        if isinstance(result, dict):
            raw_sources = result.get("sources")
            if isinstance(raw_sources, list):
                for item in raw_sources:
                    source_ref = LLMHelper._normalize_source_ref(str(item))
                    if source_ref and source_ref not in extracted:
                        extracted.append(source_ref)

            if not extracted:
                path_value = result.get("path")
                if isinstance(path_value, str):
                    for item in LLMHelper._extract_sources_from_path(path_value):
                        if item not in extracted:
                            extracted.append(item)

        if extracted:
            return extracted

        source_ref = LLMHelper._normalize_source_ref(fallback_source)
        if not source_ref:
            return []
        return [source_ref]

    @staticmethod
    def _candidate_local_paths(source: str) -> List[Path]:
        """Build candidate local file paths for source reference."""
        normalized = source.strip()
        if not normalized:
            return []

        raw_path = LLMHelper._to_local_path(normalized)
        candidates: List[Path] = []
        seen: set[str] = set()

        def add_candidate(path: Path) -> None:
            key = str(path)
            if key in seen:
                return
            seen.add(key)
            candidates.append(path)

        if raw_path.is_absolute():
            add_candidate(raw_path)
            return candidates

        add_candidate(raw_path)
        add_candidate(PROJECT_ROOT / raw_path)
        add_candidate(PROJECT_ROOT / "datascience" / raw_path)
        return candidates

    @staticmethod
    def _resolve_existing_local_path(source: str) -> Optional[Path]:
        """Resolve source ref to existing local file path when possible."""
        if LLMHelper._is_remote_source(source):
            return None

        for candidate in LLMHelper._candidate_local_paths(source):
            if candidate.exists() and candidate.is_file():
                return candidate

        return None

    @staticmethod
    def _document_content_hash(text: str) -> str:
        """Return stable hash for document-content deduplication."""
        return hashlib.sha256(text.encode("utf-8")).hexdigest()

    def _build_context(
        self,
        top_results: List[Any],
        full_source_docs_k: int = 0,
        ranked_source_chunks: Optional[List[dict[str, Any]]] = None,
        independent_chunks: Optional[List[dict[str, Any]]] = None,
    ) -> str:
        """Build retrieval context from graph facts, docs, and vector chunks."""
        triplet_parts: List[str] = []
        ranked_sources: List[str] = []

        for index, result in enumerate(top_results, 1):
            if isinstance(result, dict):
                source = result.get("path") or f"source_{index}"
                text = result.get("text") or ""
            else:
                source = f"source_{index}"
                text = str(result)

            source_refs = self._extract_result_sources(result, source)
            for source_ref in source_refs:
                if source_ref not in ranked_sources:
                    ranked_sources.append(source_ref)

            triplet_parts.append(f"Source: {source}\nFact: {text}")

        sections: List[str] = []
        if triplet_parts:
            sections.append(
                "Triplet facts from graph retrieval:\n\n"
                + "\n\n".join(triplet_parts)
            )

        full_docs_limit = max(0, int(full_source_docs_k))
        if full_docs_limit > 0 and ranked_sources:
            full_doc_parts: List[str] = []
            seen_doc_paths: set[str] = set()
            seen_doc_hashes: set[str] = set()

            for source_ref in ranked_sources:
                resolved_path = self._resolve_existing_local_path(source_ref)
                source_path_key: Optional[str] = None
                if resolved_path is not None:
                    try:
                        source_path_key = str(resolved_path.resolve())
                    except OSError:
                        source_path_key = str(resolved_path)

                    if source_path_key in seen_doc_paths:
                        continue

                full_text = self._extract_local_document_text(
                    str(resolved_path) if resolved_path is not None else source_ref,
                    log_not_found=False,
                )
                if not full_text:
                    continue

                content_hash = self._document_content_hash(full_text)
                if content_hash in seen_doc_hashes:
                    continue

                seen_doc_hashes.add(content_hash)
                if source_path_key is not None:
                    seen_doc_paths.add(source_path_key)

                full_doc_parts.append(
                    f"Document source: {source_ref}\n"
                    f"Document text:\n{full_text}"
                )
                if len(full_doc_parts) >= full_docs_limit:
                    break

            if full_doc_parts:
                sections.append(
                    "Full source documents for top-ranked sources:\n\n"
                    + "\n\n".join(full_doc_parts)
                )

        ranked_chunk_parts: List[str] = []
        chunk_seen_hashes: set[str] = set()
        for chunk in ranked_source_chunks or []:
            chunk_text = str(chunk.get("chunk_text") or "").strip()
            source_file = self._normalize_source_ref(chunk.get("source_file"))
            if not chunk_text or not source_file:
                continue

            chunk_hash = self._document_content_hash(f"{source_file}|{chunk_text}")
            if chunk_hash in chunk_seen_hashes:
                continue
            chunk_seen_hashes.add(chunk_hash)

            score = float(chunk.get("distance") or 0.0)
            ranked_chunk_parts.append(
                f"Chunk source: {source_file}\n"
                f"Chunk relevance: {score:.4f}\n"
                f"Chunk text:\n{chunk_text}"
            )

        if ranked_chunk_parts:
            sections.append(
                "Relevant chunks from ranked triplet sources (positions 6-10):\n\n"
                + "\n\n".join(ranked_chunk_parts)
            )

        independent_chunk_parts: List[str] = []
        for chunk in independent_chunks or []:
            chunk_text = str(chunk.get("chunk_text") or "").strip()
            source_file = self._normalize_source_ref(chunk.get("source_file"))
            if not chunk_text or not source_file:
                continue

            chunk_hash = self._document_content_hash(f"{source_file}|{chunk_text}")
            if chunk_hash in chunk_seen_hashes:
                continue
            chunk_seen_hashes.add(chunk_hash)

            score = float(chunk.get("distance") or 0.0)
            independent_chunk_parts.append(
                f"Chunk source: {source_file}\n"
                f"Chunk relevance: {score:.4f}\n"
                f"Chunk text:\n{chunk_text}"
            )

        if independent_chunk_parts:
            sections.append(
                "Additional independent vector-retrieved chunks:\n\n"
                + "\n\n".join(independent_chunk_parts)
            )

        return "\n\n".join(sections)

    @staticmethod
    def _normalize_relation_type(value: str) -> str:
        """Normalize relation label for graph usage."""
        normalized = re.sub(r"[^A-Z0-9]+", "_", value.upper()).strip("_")
        return normalized or "RELATED_TO"

    @staticmethod
    def _normalize_confidence(value: Optional[float]) -> Optional[float]:
        """Clamp confidence into [0, 1] when value is present."""
        if value is None:
            return None
        try:
            return max(0.0, min(1.0, float(value)))
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _normalize_relation_presence(value: str) -> str:
        """Normalize relation presence flag for graph storage."""
        if not (value or "").strip():
            return RELATION_EXISTS_DEFAULT
        normalized = LLMHelper._normalize_relation_type(value)
        if not normalized:
            return RELATION_EXISTS_DEFAULT
        return normalized

    @staticmethod
    def _normalize_abstract_label(value: str, fallback: str = "entity") -> str:
        """Normalize abstract node label such as human/place/organization."""
        cleaned = re.sub(r"[^0-9A-Za-zА-Яа-яЁё\s\-]", " ", value or "")
        cleaned = re.sub(r"\s+", " ", cleaned).strip().lower()
        return cleaned or fallback

    @staticmethod
    def _normalize_relation_phrase(value: str) -> str:
        """Normalize semantic relation phrase while preserving readability."""
        cleaned = re.sub(r"[^0-9A-Za-zА-Яа-яЁё\s\-]", " ", value or "")
        cleaned = re.sub(r"\s+", " ", cleaned).strip().lower()
        return cleaned or "related to"

    @staticmethod
    def _normalize_entity_name(value: str) -> str:
        """Normalize concrete entity name and trim noisy punctuation."""
        cleaned = re.sub(r"\s+", " ", value or "").strip()
        return cleaned.strip(" \t\n\r,.;:!?()[]{}\"'")

    @staticmethod
    def _normalize_query_entity_text(value: str) -> str:
        """Normalize entity text from user query for local matching."""
        cleaned = re.sub(r"[^0-9A-Za-zА-Яа-яЁёҮүҢңӨө\s\-]", " ", value or "")
        cleaned = re.sub(r"\s+", " ", cleaned).strip().lower()
        return cleaned

    @staticmethod
    def _heuristic_query_entities(
        user_query: str,
    ) -> List[dict[str, str]]:
        """Fallback concrete entity extraction when structured parse fails."""
        query = user_query.strip()
        if not query:
            return []

        entities: List[dict[str, str]] = []
        seen: set[str] = set()

        def add_entity(text: str, entity_type: str) -> None:
            normalized = LLMHelper._normalize_query_entity_text(text)
            if not normalized or normalized in seen:
                return
            seen.add(normalized)
            entities.append(
                {
                    "entity_text": normalized,
                    "entity_type": entity_type,
                }
            )

        for match in re.findall(r"\b(?:18|19|20)\d{2}\b", query):
            add_entity(match, "date")

        for match in re.findall(r"ст\.?\s*\d+(?:-\d+)?", query, flags=re.IGNORECASE):
            add_entity(match, "document")

        name_patterns = re.findall(
            r"\b[А-ЯЁҮҢӨ][а-яёүңө-]+(?:\s+[А-ЯЁҮҢӨ][а-яёүңө-]+){0,2}\b",
            query,
        )
        for match in name_patterns:
            add_entity(match, "person")

        location_patterns = re.findall(
            r"\b[А-ЯЁҮҢӨ][а-яёүңө-]+\s+(?:область|район|облус|город)\b",
            query,
            flags=re.IGNORECASE,
        )
        for match in location_patterns:
            add_entity(match, "place")

        return entities[:8]

    @staticmethod
    def _heuristic_abstract_relations(
        user_query: str,
    ) -> List[dict[str, str]]:
        """Fallback abstract relation templates when LLM parse fails."""
        query = user_query.lower()
        templates: List[dict[str, str]] = []
        seen_keys: set[tuple[str, str, str]] = set()

        def add_template(object_type: str, relation_type: str, subject_type: str) -> None:
            key = (object_type, relation_type, subject_type)
            if key in seen_keys:
                return
            seen_keys.add(key)
            templates.append(
                {
                    "object": object_type,
                    "relation_type": relation_type,
                    "subject": subject_type,
                }
            )

        if re.search(r"арест|камак", query):
            add_template("human", "arrested on", "date")
            add_template("human", "charged with", "charge")

        if re.search(r"реабилит|актал", query):
            add_template("human", "rehabilitated on", "date")

        if re.search(r"сколько|итого|канча", query):
            add_template("statistic", "count", "human")
            add_template("document", "contains fragment", "text")

        if re.search(r"категор|чаще|үлүш|пайыз", query):
            add_template("document", "contains fragment", "text")
            add_template("statistic", "distribution", "category")

        if re.search(r"кто|ким", query):
            add_template("human", "occupation", "occupation")

        if re.search(r"семь|жен|үй-бүл|айал", query):
            add_template("human", "family relation", "human")

        if re.search(r"почему|эмне үчүн", query) and re.search(r"реабилит|актал", query):
            add_template("human", "biography summary", "text")
            add_template("document", "contains fragment", "text")

        if not templates:
            templates.append(
                {
                    "object": "human",
                    "relation_type": "related to",
                    "subject": "event",
                }
            )

        return templates[:3]

    @staticmethod
    def _render_existing_query_templates(
        existing_templates: Optional[List[dict[str, str]]],
        limit: int = 240,
    ) -> str:
        """Render known graph type taxonomy for query planning prompts."""
        if not existing_templates:
            return (
                "Known graph type taxonomy: none yet.\n"
                "Object types: none\n"
                "Relation types: none\n"
                "Subject types: none"
            )

        object_types: set[str] = set()
        relation_types: set[str] = set()
        subject_types: set[str] = set()

        for item in existing_templates:
            object_types.add(
                LLMHelper._normalize_abstract_label(
                    item.get("object", ""),
                    fallback="entity",
                )
            )
            relation_types.add(
                LLMHelper._normalize_relation_phrase(
                    item.get("relation_type", ""),
                )
            )
            subject_types.add(
                LLMHelper._normalize_abstract_label(
                    item.get("subject", ""),
                    fallback="entity",
                )
            )

        def _render_type_block(title: str, values: set[str]) -> List[str]:
            normalized = sorted(values)
            lines = [title]
            if not normalized:
                lines.append("- none")
                return lines

            for index, value in enumerate(normalized[:limit], start=1):
                lines.append(f"{index}. {value}")

            remaining = len(normalized) - min(len(normalized), limit)
            if remaining > 0:
                lines.append(f"... and {remaining} more")

            return lines

        lines = [
            "Known graph type taxonomy (prefer these types):",
            *_render_type_block("Object types:", object_types),
            *_render_type_block("Relation types:", relation_types),
            *_render_type_block("Subject types:", subject_types),
        ]
        return "\n".join(lines)

    @staticmethod
    def _normalize_source_ref(value: Optional[str]) -> Optional[str]:
        """Normalize source file/path reference used for relation lineage."""
        if value is None:
            return None
        cleaned = re.sub(r"\s+", " ", str(value)).strip()
        return cleaned or None

    @staticmethod
    def _split_triplet_input_blocks(text: str) -> List[str]:
        """Split long input into paragraph blocks for robust parsing."""
        blocks = [
            chunk.strip()
            for chunk in re.split(r"\n\s*\n+", text)
            if chunk.strip()
        ]
        return blocks if blocks else [text.strip()]

    @staticmethod
    def _make_template_key(
        object_type: str,
        relation_type: str,
        subject_type: str,
    ) -> tuple[str, str, str]:
        """Build normalized key for abstract relation template uniqueness."""
        return (
            LLMHelper._normalize_abstract_label(object_type),
            LLMHelper._normalize_relation_phrase(relation_type),
            LLMHelper._normalize_abstract_label(subject_type),
        )

    @staticmethod
    def _make_triplet_key(item: TripletExtractionClass) -> tuple[str, str, str, str, str]:
        """Build normalized key for concrete triplet uniqueness."""
        return (
            LLMHelper._normalize_abstract_label(item.object),
            LLMHelper._normalize_entity_name(item.object_name).lower(),
            LLMHelper._normalize_relation_phrase(item.relation_type),
            LLMHelper._normalize_abstract_label(item.subject),
            LLMHelper._normalize_entity_name(item.subject_name).lower(),
        )

    def _build_existing_templates_prompt(self) -> str:
        """Render known graph type taxonomy for triplet prompts."""
        if not self._known_relation_templates:
            return (
                "Known graph type taxonomy: none yet.\n"
                "Object types: none\n"
                "Relation types: none\n"
                "Subject types: none"
            )

        object_types = sorted({item[0] for item in self._known_relation_templates})
        relation_types = sorted({item[1] for item in self._known_relation_templates})
        subject_types = sorted({item[2] for item in self._known_relation_templates})

        lines = ["Known graph type taxonomy from previous files:"]

        lines.append("Object types:")
        for index, value in enumerate(object_types, start=1):
            lines.append(f"{index}. {value}")

        lines.append("Relation types:")
        for index, value in enumerate(relation_types, start=1):
            lines.append(f"{index}. {value}")

        lines.append("Subject types:")
        for index, value in enumerate(subject_types, start=1):
            lines.append(f"{index}. {value}")

        return "\n".join(lines)

    def _deduplicate_and_store_triplets(
        self,
        triplets: List[TripletExtractionClass],
        max_triplets: int,
        source_file: Optional[str] = None,
    ) -> List[TripletExtractionClass]:
        """Keep unique triplets and persist template/source memory."""
        unique_triplets: List[TripletExtractionClass] = []
        local_keys: set[tuple[tuple[str, str, str, str, str], Optional[str]]] = set()
        default_source = self._normalize_source_ref(source_file)

        for item in triplets:
            item_source = self._normalize_source_ref(item.source_file) or default_source
            if item_source:
                item.source_file = item_source

            key = self._make_triplet_key(item)
            local_key = (key, item_source)
            if local_key in local_keys:
                continue

            local_keys.add(local_key)
            known_sources = self._known_triplet_sources.get(key, set())

            # Same relation from same source should be ignored.
            if item_source and item_source in known_sources:
                continue

            # Without source, fallback to old global dedup behavior.
            if not item_source and key in self._known_triplet_keys:
                continue

            self._known_triplet_keys.add(key)
            if item_source:
                self._known_triplet_sources.setdefault(key, set()).add(item_source)
            else:
                self._known_triplet_sources.setdefault(key, set())

            self._known_relation_templates.add(
                self._make_template_key(
                    object_type=item.object,
                    relation_type=item.relation_type,
                    subject_type=item.subject,
                )
            )
            unique_triplets.append(item)

            if len(unique_triplets) >= max_triplets:
                break

        return unique_triplets

    @staticmethod
    def _is_remote_source(source: str) -> bool:
        """Return True when source is an HTTP(S) or data URL."""
        normalized = source.lower()
        return normalized.startswith(("http://", "https://", "data:"))

    @staticmethod
    def _to_local_path(source: str) -> Path:
        """Convert input string to expanded local Path."""
        return Path(source).expanduser()

    @staticmethod
    def _is_text_file_path(path: Path) -> bool:
        """Return True when file extension looks like plain text."""
        return path.suffix.lower() in TEXT_FILE_SUFFIXES

    @staticmethod
    def _read_local_text_file(path: Path) -> Optional[str]:
        """Read text file with a small set of common encodings."""
        encodings = ("utf-8", "utf-8-sig", "cp1251", "cp866")
        for encoding in encodings:
            try:
                return path.read_text(encoding=encoding)
            except UnicodeDecodeError:
                continue
            except OSError as exc:
                logger.error("Error reading text file %s: %s", path, exc)
                return None
        logger.error("Unable to decode text file: %s", path)
        return None

    @staticmethod
    def _read_local_docx_file(path: Path) -> Optional[str]:
        """Read paragraph text from local .docx file."""
        try:
            with zipfile.ZipFile(path) as archive:
                document_xml = archive.read("word/document.xml")

            root = ET.fromstring(document_xml)
            namespace = {"w": DOCX_WORD_NAMESPACE}
            paragraphs: List[str] = []

            for paragraph_node in root.findall(".//w:p", namespace):
                parts = [
                    node.text
                    for node in paragraph_node.findall(".//w:t", namespace)
                    if node.text
                ]
                if parts:
                    paragraph = "".join(parts).strip()
                    if paragraph:
                        paragraphs.append(paragraph)

            return "\n\n".join(paragraphs)
        except (ET.ParseError, KeyError, OSError, zipfile.BadZipFile) as exc:
            logger.error("Error reading docx file %s: %s", path, exc)
            return None

    @staticmethod
    def _read_local_pdf_file(path: Path) -> Optional[str]:
        """Read text from local .pdf file."""
        try:
            from pypdf import PdfReader
        except ImportError:
            logger.error(
                "pypdf is required for local PDF extraction. "
                "Install it with: pip install pypdf"
            )
            return None

        try:
            reader = PdfReader(str(path))
            pages: List[str] = []
            for page in reader.pages:
                page_text = (page.extract_text() or "").strip()
                if page_text:
                    pages.append(page_text)
            return "\n\n".join(pages)
        except Exception as exc:
            logger.error("Error reading pdf file %s: %s", path, exc)
            return None

    def _extract_local_document_text(
        self,
        file_source: str,
        log_not_found: bool = True,
    ) -> Optional[str]:
        """Extract full text from local .txt/.docx/.pdf file."""
        source = file_source.strip()
        if not source:
            if log_not_found:
                logger.error("Empty document source provided.")
            return None

        if self._is_remote_source(source):
            if log_not_found:
                logger.error(
                    "Remote document source is not supported. "
                    "Use a local .txt/.docx/.pdf file path."
                )
            return None

        local_path = self._resolve_existing_local_path(source)
        if local_path is None:
            if log_not_found:
                logger.error("Local document not found: %s", source)
            return None

        suffix = local_path.suffix.lower()
        if suffix == ".docx":
            return self._read_local_docx_file(local_path)
        if suffix == ".pdf":
            return self._read_local_pdf_file(local_path)
        if self._is_text_file_path(local_path):
            return self._read_local_text_file(local_path)

        logger.error("Unsupported document type for local extraction: %s", suffix)
        return None

    @staticmethod
    def _extract_doc_data_from_text(raw_text: str) -> List[str]:
        """Return full document text as a single item without chunking."""
        normalized = raw_text.replace("\r\n", "\n").strip()
        if not normalized:
            return []
        return [normalized]

    def _build_input_image_payload(self, image_source: str) -> Optional[dict]:
        """Build Responses API input_image payload from URL or local path."""
        source = image_source.strip()
        if not source:
            logger.error("Empty image source provided.")
            return None

        if self._is_remote_source(source):
            return {"type": "input_image", "image_url": source}

        local_path = self._to_local_path(source)
        if not local_path.exists() or not local_path.is_file():
            logger.error("Local image not found: %s", source)
            return None

        try:
            mime_type = mimetypes.guess_type(local_path.name)[0]
            if not mime_type:
                mime_type = "image/png"
            encoded = base64.b64encode(local_path.read_bytes()).decode("ascii")
            data_url = f"data:{mime_type};base64,{encoded}"
            return {"type": "input_image", "image_url": data_url}
        except Exception as exc:
            logger.error("Error reading local image: %s", exc)
            return None

    async def get_llm_questions(
        self,
        user_query: str,
        top_k: int = 3,
        lang: str = "ru",
    ) -> Optional[List[str]]:
        """
        Generate semantic retrieval queries from a user question.

        Returns:
            Optional[List[str]]: Expanded retrieval queries or None on error.
        """
        prompt = (
            "Generate high-quality retrieval queries "
            "for a knowledge graph.\n"
            f"Return the minimum sufficient number of concise queries, up to {top_k}.\n"
            "Avoid duplicates and keep each query focused.\n\n"
            f"{self._language_hint(lang)}\n\n"
            f"User query:\n{user_query}"
        )

        parsed = await self._parse_structured(
            instructions=QUERY_EXPANSION_INSTRUCTION,
            input_data=prompt,
            text_format=Queries,
        )
        if not parsed:
            return None

        questions: List[str] = []
        for item in parsed.questions:
            candidate = item.question.strip()
            if candidate:
                questions.append(candidate)
        return questions[:top_k]

    async def get_query_abstract_relations(
        self,
        user_query: str,
        max_relations: int = 3,
        existing_templates: Optional[List[dict[str, str]]] = None,
        lang: str = "ru",
    ) -> List[dict[str, str]]:
        """
        Extract abstract relation templates from user request.

        The method returns only abstract triples in object -> relation_type ->
        subject form without concrete entity names.

        Returns:
            List[dict[str, str]]: Relation templates for retrieval.
        """
        known_templates_prompt = self._render_existing_query_templates(
            existing_templates,
        )

        prompt = (
            "Extract abstract relation templates needed to answer the "
            "user request.\n"
            "Return fields only: object, relation_type, subject.\n"
            "Do not include concrete names, dates, IDs, or citations.\n"
            "Use concise abstract labels like human, place, year, document, "
            "event, document.\n"
            "Prefer known graph object/relation/subject types when possible.\n"
            "Create a new template only if no known template fits.\n"
            f"Return up to {max_relations} templates.\n"
            "Avoid duplicates.\n\n"
            f"{known_templates_prompt}\n\n"
            f"{self._language_hint(lang)}\n\n"
            f"User query:\n{user_query}"
        )

        parsed = await self._parse_structured(
            instructions=ABSTRACT_QUERY_RELATION_INSTRUCTION,
            input_data=prompt,
            text_format=AbstractQueryRelationList,
        )

        if not parsed:
            return self._heuristic_abstract_relations(user_query)

        templates: List[dict[str, str]] = []
        seen: set[tuple[str, str, str]] = set()

        for item in parsed.relations:
            object_type = self._normalize_abstract_label(item.object)
            relation_type = self._normalize_relation_phrase(item.relation_type)
            subject_type = self._normalize_abstract_label(item.subject)

            key = (object_type, relation_type, subject_type)
            if key in seen:
                continue
            seen.add(key)

            templates.append(
                {
                    "object": object_type,
                    "relation_type": relation_type,
                    "subject": subject_type,
                }
            )

            if len(templates) >= max_relations:
                break

        if not templates:
            return self._heuristic_abstract_relations(user_query)

        fallback_templates = self._heuristic_abstract_relations(user_query)
        for item in fallback_templates:
            key = (
                self._normalize_abstract_label(item.get("object")),
                self._normalize_relation_phrase(item.get("relation_type")),
                self._normalize_abstract_label(item.get("subject")),
            )
            if key in seen:
                continue
            seen.add(key)
            templates.append(
                {
                    "object": key[0],
                    "relation_type": key[1],
                    "subject": key[2],
                }
            )
            if len(templates) >= max_relations:
                break

        return templates

    async def get_query_entities(
        self,
        user_query: str,
        max_entities: int = 8,
        lang: str = "ru",
    ) -> List[dict[str, str]]:
        """
        Extract concrete named entities from user query.

        Returns:
            List[dict[str, str]]: Items with entity_text and entity_type.
        """
        prompt = (
            "Extract concrete entities from user request for graph filtering.\n"
            "Return only entity_text and entity_type.\n"
            "Entity types: person, place, organization, date, document, other.\n"
            "Keep exact forms from user query when possible.\n"
            f"Return up to {max_entities} entities.\n"
            "Avoid duplicates.\n\n"
            f"{self._language_hint(lang)}\n\n"
            f"User query:\n{user_query}"
        )

        parsed = await self._parse_structured(
            instructions=QUERY_ENTITY_EXTRACTION_INSTRUCTION,
            input_data=prompt,
            text_format=QueryEntityList,
        )

        if not parsed:
            return self._heuristic_query_entities(user_query)

        entities: List[dict[str, str]] = []
        seen: set[str] = set()

        for item in parsed.entities:
            normalized_text = self._normalize_query_entity_text(item.entity_text)
            if not normalized_text:
                continue
            if normalized_text in seen:
                continue

            entity_type = self._normalize_abstract_label(
                item.entity_type,
                fallback="other",
            )
            seen.add(normalized_text)
            entities.append(
                {
                    "entity_text": normalized_text,
                    "entity_type": entity_type,
                }
            )

            if len(entities) >= max_entities:
                break

        if not entities:
            return self._heuristic_query_entities(user_query)

        return entities

    @staticmethod
    def _build_fallback_document_title(
        text: str,
        source_hint: Optional[str],
    ) -> str:
        """Build deterministic fallback title when parser did not return one."""
        source_stem = Path(source_hint or "").stem.strip()
        if source_stem:
            normalized = re.sub(r"[_\-]+", " ", source_stem).strip()
            if normalized:
                return normalized[:140]

        for line in text.splitlines():
            candidate = re.sub(r"\s+", " ", line).strip()
            if len(candidate) >= 3:
                return candidate[:140]

        return "Untitled document"

    @staticmethod
    def _build_fallback_short_description(text: str) -> str:
        """Build a compact fallback summary from raw text."""
        compact = re.sub(r"\s+", " ", text).strip()
        if not compact:
            return ""

        if len(compact) <= 320:
            return compact
        return f"{compact[:317].rstrip()}..."

    async def extract_document_card(
        self,
        text: str,
        lang: str = "ru",
        source_hint: Optional[str] = None,
    ) -> Optional[dict[str, Any]]:
        """
        Extract one universal document card from source text.

        Returns:
            Optional[dict[str, Any]]: Normalized card payload
                with title/short_description/source/status.
        """
        raw_text = (text or "").strip()
        if not raw_text:
            return None

        prompt = (
            "Extract one universal document card from the provided text.\n"
            "Card must work for any document type: archival record, "
            "biography, letter, report, protocol, and similar.\n"
            "Return fields: title, short_description, source, status.\n"
            "title should be concise and factual.\n"
            "short_description should summarize key facts in 1-3 sentences.\n"
            "source is optional source reference if present in text.\n"
            "status should be one of: verified, pending, draft.\n"
            "If some field is missing, return null for it.\n"
            "Do not invent facts that are not present in the text.\n\n"
            f"{self._language_hint(lang)}\n\n"
            f"Source hint: {source_hint or 'unknown'}\n\n"
            f"Text:\n{raw_text}"
        )

        parsed = await self._parse_structured(
            instructions=DATA_EXTRACTION_INSTRUCTION,
            input_data=prompt,
            text_format=DocumentCardExtraction,
        )
        if not parsed:
            return None

        title = self._normalize_entity_name(parsed.title)
        if not title:
            title = self._build_fallback_document_title(raw_text, source_hint)

        source_value = (
            self._normalize_source_ref(parsed.source)
            or self._normalize_source_ref(source_hint)
            or "uploaded source"
        )

        status_value = (parsed.status or "").strip().lower()
        if status_value not in {"verified", "pending", "draft"}:
            status_value = "pending"

        short_description = (parsed.short_description or "").strip()
        if not short_description:
            short_description = self._build_fallback_short_description(raw_text)

        return {
            "title": title,
            "short_description": short_description or None,
            "source": source_value,
            "status": status_value,
        }

    async def get_rag_decision(
        self,
        user_query: str,
        n_questions: int = 1,
        lang: str = "ru",
    ) -> Optional[RAGDecision]:
        """
        Decide if retrieval is required and generate retrieval queries.

        Returns:
            Optional[RAGDecision]: Structured routing decision
                or None on error.
        """
        prompt = (
            "Decide if retrieval from an external knowledge base is needed.\n"
            "Retrieval is usually needed for factual, specific, or "
            "context-dependent questions.\n"
            "Retrieval is usually not needed for small talk, greetings, "
            "or pure opinion prompts.\n"
            f"If needed, produce the minimum sufficient number of focused search queries, up to {n_questions}.\n"
            "If not needed, return an empty list of queries.\n\n"
            f"{self._language_hint(lang)}\n\n"
            f"User query:\n{user_query}"
        )

        decision = await self._parse_structured(
            instructions=RAG_ROUTER_INSTRUCTION,
            input_data=prompt,
            text_format=RAGDecision,
        )
        if not decision:
            return None

        if decision.is_rag_needed and not decision.questions:
            decision.questions = [Query(question=user_query)]
        if not decision.is_rag_needed:
            decision.questions = []
        return decision

    async def get_rag_retrieval_plan(
        self,
        user_query: str,
        n_questions: int = 1,
        max_relations: int = 3,
        max_entities: int = 8,
        existing_templates: Optional[List[dict[str, str]]] = None,
        lang: str = "ru",
    ) -> Optional[RAGRetrievalPlan]:
        """
        Build unified RAG retrieval plan in a single structured parse call.

        Returns:
            Optional[RAGRetrievalPlan]: Normalized retrieval plan or None.
        """
        max_questions = max(1, int(n_questions))
        max_relations = max(1, int(max_relations))
        max_entities = max(1, int(max_entities))
        known_templates_prompt = self._render_existing_query_templates(
            existing_templates,
        )

        prompt = (
            "Analyze user request and build a retrieval plan for graph RAG.\n"
            "Return fields only: is_rag_needed, questions, "
            "abstract_relations, query_entities.\n"
            "If retrieval is not needed, set is_rag_needed=false and return "
            "empty lists.\n"
            f"If retrieval is needed, return the minimum sufficient number "
            f"of focused search queries, up to {max_questions}.\n"
            "Each query must be concise and non-duplicated.\n"
            f"Return up to {max_relations} abstract relation templates in "
            "abstract_relations using only: object, relation_type, subject.\n"
            "Do not include concrete names in abstract_relations.\n"
            f"Return up to {max_entities} concrete entities in query_entities "
            "using only: entity_text, entity_type.\n"
            "Entity types: person, place, organization, date, document, other.\n"
            "Prefer known graph object/relation/subject types when possible.\n"
            "Avoid duplicates in all lists.\n\n"
            f"{known_templates_prompt}\n\n"
            f"{self._language_hint(lang)}\n\n"
            f"User query:\n{user_query}"
        )

        plan = await self._parse_structured(
            instructions=RAG_ROUTER_INSTRUCTION,
            input_data=prompt,
            text_format=RAGRetrievalPlan,
        )
        if not plan:
            return None

        normalized_questions: List[Query] = []
        seen_questions: set[str] = set()
        for item in plan.questions:
            question = (item.question or "").strip()
            if not question or question in seen_questions:
                continue
            seen_questions.add(question)
            normalized_questions.append(Query(question=question))
            if len(normalized_questions) >= max_questions:
                break

        normalized_relations: List[AbstractQueryRelation] = []
        seen_relations: set[tuple[str, str, str]] = set()
        for item in plan.abstract_relations:
            object_type = self._normalize_abstract_label(item.object)
            relation_type = self._normalize_relation_phrase(item.relation_type)
            subject_type = self._normalize_abstract_label(item.subject)

            key = (object_type, relation_type, subject_type)
            if key in seen_relations:
                continue
            seen_relations.add(key)
            normalized_relations.append(
                AbstractQueryRelation(
                    object=object_type,
                    relation_type=relation_type,
                    subject=subject_type,
                )
            )
            if len(normalized_relations) >= max_relations:
                break

        normalized_entities: List[QueryEntity] = []
        seen_entities: set[str] = set()
        for item in plan.query_entities:
            entity_text = self._normalize_query_entity_text(item.entity_text)
            if not entity_text or entity_text in seen_entities:
                continue
            seen_entities.add(entity_text)
            entity_type = self._normalize_abstract_label(
                item.entity_type,
                fallback="other",
            )
            normalized_entities.append(
                QueryEntity(
                    entity_text=entity_text,
                    entity_type=entity_type,
                )
            )
            if len(normalized_entities) >= max_entities:
                break

        if not plan.is_rag_needed:
            return RAGRetrievalPlan(
                is_rag_needed=False,
                questions=[],
                abstract_relations=[],
                query_entities=[],
            )

        if not normalized_questions and user_query.strip():
            normalized_questions = [Query(question=user_query.strip())]

        if not normalized_relations:
            for item in self._heuristic_abstract_relations(user_query):
                object_type = self._normalize_abstract_label(
                    item.get("object", "entity"),
                )
                relation_type = self._normalize_relation_phrase(
                    item.get("relation_type", "related to"),
                )
                subject_type = self._normalize_abstract_label(
                    item.get("subject", "entity"),
                )
                key = (object_type, relation_type, subject_type)
                if key in seen_relations:
                    continue
                seen_relations.add(key)
                normalized_relations.append(
                    AbstractQueryRelation(
                        object=object_type,
                        relation_type=relation_type,
                        subject=subject_type,
                    )
                )
                if len(normalized_relations) >= max_relations:
                    break

        if not normalized_entities:
            for item in self._heuristic_query_entities(user_query):
                entity_text = self._normalize_query_entity_text(
                    item.get("entity_text", ""),
                )
                if not entity_text or entity_text in seen_entities:
                    continue
                seen_entities.add(entity_text)
                entity_type = self._normalize_abstract_label(
                    item.get("entity_type", "other"),
                    fallback="other",
                )
                normalized_entities.append(
                    QueryEntity(
                        entity_text=entity_text,
                        entity_type=entity_type,
                    )
                )
                if len(normalized_entities) >= max_entities:
                    break

        return RAGRetrievalPlan(
            is_rag_needed=True,
            questions=normalized_questions,
            abstract_relations=normalized_relations,
            query_entities=normalized_entities,
        )

    async def get_llm_direct_response(
        self,
        user_query: str,
        lang: str = "ru",
        previous_response_id: Optional[str] = None,
    ) -> Tuple[Optional[str], Optional[str]]:
        """
        Generate a direct response without retrieval context.

        Returns:
            Tuple[Optional[str], Optional[str]]: Response text and response ID.
        """
        prompt = (
            f"{self._language_hint(lang)}\n\n"
            "Answer the user clearly and in sufficient detail. "
            "Prefer a structured answer with bullet points and concrete facts.\n\n"
            f"User query:\n{user_query}"
        )
        return await self._create_text_response(
            prompt=prompt,
            previous_response_id=previous_response_id,
        )

    async def stream_llm_direct_response(
        self,
        user_query: str,
        lang: str = "ru",
        previous_response_id: Optional[str] = None,
    ) -> AsyncGenerator[dict, None]:
        """
        Stream a direct response without retrieval context.

        Yields:
            dict: Delta, done, or error payload compatible with SSE style.
        """
        prompt = (
            f"{self._language_hint(lang)}\n\n"
            "Answer the user clearly and in sufficient detail. "
            "Prefer a structured answer with bullet points and concrete facts.\n\n"
            f"User query:\n{user_query}"
        )

        async for chunk in self._stream_text_response(
            prompt=prompt,
            previous_response_id=previous_response_id,
        ):
            yield chunk

    async def get_llm_response(
        self,
        user_query: str,
        top_results: List[Any],
        lang: str = "ru",
        full_source_docs_k: int = 0,
        ranked_source_chunks: Optional[List[dict[str, Any]]] = None,
        independent_chunks: Optional[List[dict[str, Any]]] = None,
        previous_response_id: Optional[str] = None,
    ) -> Tuple[Optional[str], Optional[str]]:
        """
        Generate an answer grounded in retrieval context.

        Returns:
            Tuple[Optional[str], Optional[str]]: Response text and response ID.
        """
        context = self._build_context(
            top_results,
            full_source_docs_k=full_source_docs_k,
            ranked_source_chunks=ranked_source_chunks,
            independent_chunks=independent_chunks,
        )
        prompt = (
            f"{self._language_hint(lang)}\n\n"
            "Answer the user question using relevant information from "
            "the provided retrieval context.\n"
            "Context contains all retrieved relevant concrete triplet facts "
            "plus full source text for top-ranked sources.\n"
            "It may also include source-aware and independent vector chunks.\n"
            "Write in natural language for end users.\n"
            "Do not dump raw triplets or repeat context verbatim.\n"
            "If context is insufficient, clearly say what is missing.\n"
            "Mention source names briefly when useful.\n\n"
            f"User query:\n{user_query}\n\n"
            f"Context:\n{context}"
        )

        return await self._create_text_response(
            prompt=prompt,
            previous_response_id=previous_response_id,
        )

    async def stream_llm_response(
        self,
        user_query: str,
        top_results: List[Any],
        lang: str = "ru",
        full_source_docs_k: int = 0,
        ranked_source_chunks: Optional[List[dict[str, Any]]] = None,
        independent_chunks: Optional[List[dict[str, Any]]] = None,
        previous_response_id: Optional[str] = None,
    ) -> AsyncGenerator[dict, None]:
        """
        Stream an answer grounded in retrieval context.

        Yields:
            dict: Delta, done, or error payload compatible with SSE style.
        """
        context = self._build_context(
            top_results,
            full_source_docs_k=full_source_docs_k,
            ranked_source_chunks=ranked_source_chunks,
            independent_chunks=independent_chunks,
        )
        prompt = (
            f"{self._language_hint(lang)}\n\n"
            "Answer the user question using relevant information from "
            "the provided retrieval context.\n"
            "Context contains all retrieved relevant concrete triplet facts "
            "plus full source text for top-ranked sources.\n"
            "It may also include source-aware and independent vector chunks.\n"
            "Write in natural language for end users.\n"
            "Do not dump raw triplets or repeat context verbatim.\n"
            "If the context is insufficient, clearly say what is missing.\n"
            "Mention source names briefly when useful.\n\n"
            f"User query:\n{user_query}\n\n"
            f"Context:\n{context}"
        )

        async for chunk in self._stream_text_response(
            prompt=prompt,
            previous_response_id=previous_response_id,
        ):
            yield chunk

    async def get_doc_data(self, file_url: str) -> Optional[List[str]]:
        """
        Extract full text locally from .txt/.docx/.pdf without chunking.

        Remote document URLs are intentionally not supported in this flow.

        Returns:
            Optional[List[str]]: One-item list with full text or None on error.
        """
        text_content = self._extract_local_document_text(file_url)
        if text_content is None:
            return None

        return self._extract_doc_data_from_text(text_content)

    async def get_image_data(self, image_url: str) -> Optional[List[str]]:
        """
        Extract paragraph-level text blocks from URL or local image path.

        Returns:
            Optional[List[str]]: Extracted paragraphs or None on error.
        """
        image_payload = self._build_input_image_payload(image_url)
        if not image_payload:
            return None

        parsed = await self._parse_structured(
            instructions=DATA_EXTRACTION_INSTRUCTION,
            input_data=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "input_text",
                            "text": "Extract clean paragraphs from this image.",
                        },
                        image_payload,
                    ],
                }
            ],
            text_format=DocumentDataExtraction,
        )
        if not parsed:
            return None

        return [
            item.paragraph
            for item in parsed.points
            if item.paragraph.strip()
        ]

    def _build_triplet_prompt(
        self,
        *,
        text: str,
        max_triplets: int,
        lang: str,
        existing_templates: str,
    ) -> str:
        """Build a structured prompt for triplet extraction."""
        return (
            "Extract factual graph links from text.\n"
            "Extract as much factual information as possible from the text.\n"
            "Do not omit relevant facts that can be represented as triplets.\n"
            "Use object-relation-subject structure with exact fields:\n"
            "- object: abstract source type (example: human)\n"
            "- object_name: concrete source entity (example: Aman)\n"
            "- relation: relation presence flag (prefer HAS_RELATION)\n"
            "- relation_type: semantic relation type (example: born in)\n"
            "- subject: abstract target type (example: place)\n"
            "- subject_name: concrete target entity (example: California)\n"
            f"Return at most {max_triplets} triplets.\n"
            "Return only unique triplets.\n"
            "Prefer known object/relation/subject types when they fit.\n"
            "Combine known types into templates when possible.\n"
            "If a fact cannot be represented by known types, create a new "
            "type/template and extract the triplet.\n"
            "Skip uncertain or contradictory claims.\n"
            "Add short evidence snippets when possible.\n\n"
            f"{existing_templates}\n\n"
            f"{self._language_hint(lang)}\n\n"
            f"Text:\n{text}"
        )

    def _prepare_parsed_triplets(
        self,
        parsed: TripletExtractionClassList,
        source_file: Optional[str],
    ) -> List[TripletExtractionClass]:
        """Normalize parsed triplets and filter noisy/empty entries."""
        prepared: List[TripletExtractionClass] = []
        for item in parsed.triplets:
            object_type = self._normalize_abstract_label(item.object)
            subject_type = self._normalize_abstract_label(item.subject)
            object_name = self._normalize_entity_name(item.object_name)
            subject_name = self._normalize_entity_name(item.subject_name)
            relation_presence = RELATION_EXISTS_DEFAULT
            raw_relation_type = (item.relation_type or "").strip()
            relation_type = self._normalize_relation_phrase(raw_relation_type)

            # Handle partially filled structured outputs more robustly.
            if not object_name:
                object_name = self._normalize_entity_name(item.object)
            if not subject_name:
                subject_name = self._normalize_entity_name(item.subject)
            if (
                not raw_relation_type
                and (item.relation or "").strip()
                and item.relation.upper() != RELATION_EXISTS_DEFAULT
            ):
                relation_type = self._normalize_relation_phrase(item.relation)

            if not object_name or not subject_name:
                continue
            if relation_type.upper() in FALLBACK_NOISE_VALUES:
                continue
            if object_name.upper() in FALLBACK_NOISE_VALUES:
                continue
            if subject_name.upper() in FALLBACK_NOISE_VALUES:
                continue

            prepared.append(
                TripletExtractionClass(
                    object=object_type,
                    object_name=object_name,
                    relation=relation_presence,
                    relation_type=relation_type,
                    subject=subject_type,
                    subject_name=subject_name,
                    source_file=self._normalize_source_ref(source_file),
                    evidence=(item.evidence or "").strip() or None,
                    confidence=self._normalize_confidence(item.confidence),
                )
            )
        return prepared

    async def extract_triplets(
        self,
        text: str,
        max_triplets: int = 30,
        lang: str = "ru",
        source_file: Optional[str] = None,
    ) -> Optional[List[TripletExtractionClass]]:
        """
        Extract knowledge graph triplets from free text.

        Returns:
            Optional[List[TripletExtractionClass]]: Triplets or None on error.
        """
        if not text.strip():
            return []

        existing_templates = self._build_existing_templates_prompt()
        prompt = self._build_triplet_prompt(
            text=text,
            max_triplets=max_triplets,
            lang=lang,
            existing_templates=existing_templates,
        )

        parsed = await self._parse_structured(
            instructions=TRIPLET_EXTRACTION_INSTRUCTION,
            input_data=prompt,
            text_format=TripletExtractionClassList,
        )

        if parsed:
            prepared = self._prepare_parsed_triplets(
                parsed=parsed,
                source_file=source_file,
            )

            return self._deduplicate_and_store_triplets(
                prepared,
                max_triplets=max_triplets,
                source_file=source_file,
            )

        blocks = self._split_triplet_input_blocks(text)
        if len(blocks) > 1:
            parsed_triplets: List[TripletExtractionClass] = []
            for block in blocks[:20]:
                block_prompt = self._build_triplet_prompt(
                    text=block,
                    max_triplets=max_triplets,
                    lang=lang,
                    existing_templates=existing_templates,
                )
                block_parsed = await self._parse_structured(
                    instructions=TRIPLET_EXTRACTION_INSTRUCTION,
                    input_data=block_prompt,
                    text_format=TripletExtractionClassList,
                )
                if not block_parsed:
                    continue
                parsed_triplets.extend(
                    self._prepare_parsed_triplets(
                        parsed=block_parsed,
                        source_file=source_file,
                    )
                )
                if len(parsed_triplets) >= max_triplets:
                    break

            if parsed_triplets:
                return self._deduplicate_and_store_triplets(
                    parsed_triplets,
                    max_triplets=max_triplets,
                    source_file=source_file,
                )

        logger.warning(
            "Triplet extraction skipped: structured parse did not return JSON."
        )
        return []

    async def extract_triplets_from_file(
        self,
        file_url: str,
        max_triplets: int = 30,
        lang: str = "ru",
    ) -> Optional[List[TripletExtractionClass]]:
        """
        Extract triplets from a local document file by extraction + NER.

        Returns:
            Optional[List[TripletExtractionClass]]: Triplets or None on error.
        """
        doc_data = await self.get_doc_data(file_url)
        if doc_data is None:
            return None
        if not doc_data:
            return []
        return await self.extract_triplets(
            text="\n\n".join(doc_data),
            max_triplets=max_triplets,
            lang=lang,
            source_file=file_url,
        )

    async def extract_triplets_from_image(
        self,
        image_url: str,
        max_triplets: int = 30,
        lang: str = "ru",
    ) -> Optional[List[TripletExtractionClass]]:
        """
        Extract triplets from URL/local image by extraction + NER.

        Returns:
            Optional[List[TripletExtractionClass]]: Triplets or None on error.
        """
        image_data = await self.get_image_data(image_url)
        if image_data is None:
            return None
        if not image_data:
            return []
        return await self.extract_triplets(
            text="\n\n".join(image_data),
            max_triplets=max_triplets,
            lang=lang,
            source_file=image_url,
        )

    def build_neo4j_rows(
        self,
        triplets: List[TripletExtractionClass],
    ) -> List[dict]:
        """
        Build Neo4j parameter rows from extracted triplets.

        Returns:
            List[dict]: Rows ready for Cypher UNWIND ingestion.
        """
        rows: List[dict] = []
        for item in triplets:
            source = self._normalize_entity_name(item.object_name)
            target = self._normalize_entity_name(item.subject_name)
            relation = self._normalize_relation_presence(item.relation)
            relation_type = self._normalize_relation_phrase(item.relation_type)

            if not source or not target:
                continue

            source_type = self._normalize_abstract_label(item.object)
            target_type = self._normalize_abstract_label(item.subject)

            rows.append(
                {
                    "source": source,
                    "source_type": source_type,
                    "relation": relation,
                    "relation_type": relation_type,
                    "target": target,
                    "target_type": target_type,
                    "source_file": self._normalize_source_ref(item.source_file),
                    "evidence": (item.evidence or "").strip() or None,
                    "confidence": self._normalize_confidence(item.confidence),
                }
            )
        return rows

    def get_neo4j_upsert_query(self) -> str:
        """Return Cypher template for upserting triplets into Neo4j."""
        return NEO4J_UPSERT_QUERY

    def prepare_neo4j_payload(
        self,
        triplets: List[TripletExtractionClass],
    ) -> dict:
        """
        Build Neo4j execution payload with query and parameters.

        Returns:
            dict: {"query": <cypher>, "parameters": {"rows": [...]}}
        """
        return {
            "query": self.get_neo4j_upsert_query(),
            "parameters": {"rows": self.build_neo4j_rows(triplets)},
        }
