"""
Milvus vector database module for archive search.

This module provides optimized vector similarity search using Milvus.

It currently supports two use-cases:
1) Legacy article vector search (`MilvusArchiveSearcher`).
2) Pre-vectorized abstract triplet template index
    (`MilvusAbstractTripletIndex`) used to speed up graph retrieval.
"""
import hashlib
import logging
from typing import Any, Dict, Final, List, Optional

import numpy as np

from pymilvus import MilvusClient

from confs import config

# Configure module logger
logger = logging.getLogger(__name__)

# Collection name constants
COLLECTION_RU: Final[str] = "archive_collection"
COLLECTION_KG: Final[str] = "archive_collection_kg"
COLLECTION_ABSTRACT_TRIPLETS: Final[str] = "abstract_triplet_templates"
COLLECTION_DOCUMENT_CHUNKS: Final[str] = "document_chunks"

# Output fields for search results
OUTPUT_FIELDS: Final[List[str]] = [
    "source_doc",
    "section",
    "chapter",
    "article_title",
    "article_text"
]

ABSTRACT_OUTPUT_FIELDS: Final[List[str]] = [
    "template_key",
    "object",
    "relation_type",
    "subject",
]

DOCUMENT_CHUNK_OUTPUT_FIELDS: Final[List[str]] = [
    "source_file",
    "chunk_text",
    "chunk_index",
    "word_start",
    "word_end",
]

INT64_MAX: Final[int] = 9223372036854775807


class MilvusArchiveSearcher:
    """
    High-performance archive searcher using Milvus vector database.
    
    Features:
    - Singleton pattern for connection reuse
    - Optimized batch search
    - Multi-language support (Russian/Kyrgyz)
    - Efficient result deduplication
    """
    
    _instance: Optional["MilvusArchiveSearcher"] = None
    _client: Optional[MilvusClient] = None

    def __new__(
        cls,
        db_path: str = config.MILVUS_DB_PATH,
    ) -> "MilvusArchiveSearcher":
        """
        Singleton pattern to reuse database connection.
        
        Parameters:
            db_path (str): Path to Milvus database file.
            
        Returns:
            MilvusArchiveSearcher: Singleton instance.
        """
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self, db_path: str = config.MILVUS_DB_PATH) -> None:
        """
        Initialize Milvus client connection.

        Parameters:
            db_path (str): Path to the Milvus database file.
        """
        if self._initialized:
            return
            
        self._client = MilvusClient(db_path)
        self._initialized = True

    def search_similar_records(
        self,
        query_vectors: List[List[float]],
        top_k: int = 5,
        lang: str = 'ru'
    ) -> List[Dict[str, Any]]:
        """
        Search for most similar archive records using cosine similarity.
        
        Performs batch search across query vectors and returns
        deduplicated, sorted results.

        Parameters:
            query_vectors (List[List[float]]): List of query embedding vectors.
            top_k (int): Number of top results per query. Defaults to 5.
            lang (str): Language code ('ru' or 'kg'). Defaults to 'ru'.

        Returns:
            List[Dict[str, Any]]: Structured search results with
                distance, path, and text fields. Sorted by relevance.
        """
        collection_name = COLLECTION_KG if lang == 'kg' else COLLECTION_RU

        try:
            results = self._client.search(
                collection_name=collection_name,
                data=query_vectors,
                limit=top_k,
                search_params={"metric_type": "COSINE"},
                output_fields=OUTPUT_FIELDS,
            )
        except Exception as e:
            logger.error("Milvus search error: %s", e)
            return []

        # Use dict for deduplication by article text
        seen_texts: Dict[str, Dict[str, Any]] = {}
        
        for query_results in results:
            for result in query_results:
                entity = result['entity']
                text = entity['article_text']
                
                # Keep highest scoring result for duplicate texts
                if text not in seen_texts or result['distance'] > seen_texts[text]['distance']:
                    seen_texts[text] = {
                        'distance': result['distance'],
                        'path': '\n'.join([
                            f"Source: {entity['source_doc']}",
                            f"Section: {entity['section']}",
                            f"Chapter: {entity['chapter']}",
                            f"Title: {entity['article_title']}"
                        ]),
                        'text': text
                    }

        # Sort by distance (highest similarity first)
        structured_results = sorted(
            seen_texts.values(),
            key=lambda x: x['distance'],
            reverse=True
        )

        return structured_results


class MilvusAbstractTripletIndex:
    """
    Milvus index for pre-vectorized abstract relation templates.

    The index stores vectors for abstract triplets in the form:
    object -> relation_type -> subject

    It is designed to avoid re-encoding all graph templates on every query.
    """

    _instance: Optional["MilvusAbstractTripletIndex"] = None

    def __new__(
        cls,
        db_path: str = config.MILVUS_DB_PATH,
        collection_name: str = config.MILVUS_ABSTRACT_COLLECTION,
        metric_type: str = "COSINE",
    ) -> "MilvusAbstractTripletIndex":
        """Return singleton instance for template index."""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(
        self,
        db_path: str = config.MILVUS_DB_PATH,
        collection_name: str = config.MILVUS_ABSTRACT_COLLECTION,
        metric_type: str = "COSINE",
    ) -> None:
        """Initialize Milvus client for abstract template index."""
        if self._initialized:
            return

        self._db_path = db_path
        self._collection_name = collection_name
        self._metric_type = metric_type
        self._client: Optional[MilvusClient] = None

        try:
            self._client = MilvusClient(db_path)
            self._initialized = True
        except Exception as exc:
            logger.error("Milvus template-index init error: %s", exc)
            self._client = None
            self._initialized = True

    @property
    def is_available(self) -> bool:
        """Return whether Milvus client is ready for operations."""
        return self._client is not None

    @staticmethod
    def build_template_key(
        object_type: str,
        relation_type: str,
        subject_type: str,
    ) -> str:
        """Build stable template key from abstract triplet parts."""
        return f"{object_type}|{relation_type}|{subject_type}"

    @staticmethod
    def parse_template_key(template_key: str) -> Optional[tuple[str, str, str]]:
        """Parse template key back to object/relation/subject tuple."""
        parts = [part.strip() for part in str(template_key).split("|", 2)]
        if len(parts) != 3 or not parts[0] or not parts[1] or not parts[2]:
            return None
        return (parts[0], parts[1], parts[2])

    @staticmethod
    def _stable_id_from_key(template_key: str) -> int:
        """Map template key to stable positive int64 identifier."""
        digest = hashlib.sha1(template_key.encode("utf-8")).hexdigest()
        raw_value = int(digest[:16], 16)
        stable = raw_value % INT64_MAX
        return stable or 1

    def _has_collection(self) -> bool:
        """Check whether template collection exists."""
        if not self._client:
            return False

        try:
            return self._client.has_collection(collection_name=self._collection_name)
        except Exception as exc:
            logger.error("Milvus has_collection error: %s", exc)
            return False

    def _drop_collection(self) -> None:
        """Drop template collection when it exists."""
        if not self._client:
            return

        try:
            if self._has_collection():
                self._client.drop_collection(collection_name=self._collection_name)
        except Exception as exc:
            logger.error("Milvus drop_collection error: %s", exc)

    def _create_collection(self, dimension: int) -> bool:
        """Create template collection with a given embedding dimension."""
        if not self._client:
            return False

        try:
            self._client.create_collection(
                collection_name=self._collection_name,
                dimension=max(1, int(dimension)),
                metric_type=self._metric_type,
            )
            return True
        except Exception as exc:
            logger.error("Milvus create_collection error: %s", exc)
            return False

    def sync_templates(self, rows: List[Dict[str, Any]]) -> int:
        """
        Replace template collection content with pre-vectorized rows.

        Expected row fields:
        - object
        - relation_type
        - subject
        - template_key
        - vector (list/array of floats)
        """
        if not self._client or not rows:
            return 0

        prepared: List[Dict[str, Any]] = []
        for item in rows:
            template_key = str(item.get("template_key") or "").strip()
            if not template_key:
                template_key = self.build_template_key(
                    str(item.get("object") or "entity").strip(),
                    str(item.get("relation_type") or "related to").strip(),
                    str(item.get("subject") or "entity").strip(),
                )

            raw_vector = item.get("vector")
            if raw_vector is None:
                continue

            vector = np.asarray(raw_vector, dtype=np.float32).tolist()
            if not vector:
                continue

            prepared.append(
                {
                    "id": self._stable_id_from_key(template_key),
                    "vector": vector,
                    "template_key": template_key,
                    "object": str(item.get("object") or "entity").strip(),
                    "relation_type": str(
                        item.get("relation_type") or "related to"
                    ).strip(),
                    "subject": str(item.get("subject") or "entity").strip(),
                }
            )

        if not prepared:
            return 0

        dimension = len(prepared[0]["vector"])

        self._drop_collection()
        if not self._create_collection(dimension=dimension):
            return 0

        try:
            self._client.insert(collection_name=self._collection_name, data=prepared)
            self._client.load_collection(collection_name=self._collection_name)
            return len(prepared)
        except Exception as exc:
            logger.error("Milvus template insert/load error: %s", exc)
            return 0

    def search_templates(
        self,
        query_vectors: List[List[float]],
        top_k: int = 5,
    ) -> List[Dict[str, Any]]:
        """Search nearest abstract templates for given query vectors."""
        if not self._client or not query_vectors:
            return []

        if not self._has_collection():
            return []

        try:
            results = self._client.search(
                collection_name=self._collection_name,
                data=query_vectors,
                limit=max(1, int(top_k)),
                search_params={"metric_type": self._metric_type},
                output_fields=ABSTRACT_OUTPUT_FIELDS,
            )
        except Exception as exc:
            logger.error("Milvus template search error: %s", exc)
            return []

        merged: Dict[str, Dict[str, Any]] = {}
        for per_query in results:
            for result in per_query:
                entity = result.get("entity", {})
                template_key = str(entity.get("template_key") or "").strip()
                if not template_key:
                    template_key = self.build_template_key(
                        str(entity.get("object") or "entity").strip(),
                        str(entity.get("relation_type") or "related to").strip(),
                        str(entity.get("subject") or "entity").strip(),
                    )

                score = float(result.get("distance") or 0.0)

                candidate = {
                    "template_key": template_key,
                    "object": str(entity.get("object") or "entity").strip(),
                    "relation_type": str(
                        entity.get("relation_type") or "related to"
                    ).strip(),
                    "subject": str(entity.get("subject") or "entity").strip(),
                    "distance": score,
                }

                existing = merged.get(template_key)
                if existing is None or candidate["distance"] > existing["distance"]:
                    merged[template_key] = candidate

        return sorted(
            merged.values(),
            key=lambda item: item.get("distance", 0.0),
            reverse=True,
        )


class MilvusDocumentChunkIndex:
    """Milvus index for document chunks used in vector retrieval."""

    _instance: Optional["MilvusDocumentChunkIndex"] = None

    def __new__(
        cls,
        db_path: str = config.MILVUS_DB_PATH,
        collection_name: str = getattr(
            config,
            "MILVUS_CHUNK_COLLECTION",
            COLLECTION_DOCUMENT_CHUNKS,
        ),
        metric_type: str = "COSINE",
    ) -> "MilvusDocumentChunkIndex":
        """Return singleton instance for chunk index."""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(
        self,
        db_path: str = config.MILVUS_DB_PATH,
        collection_name: str = getattr(
            config,
            "MILVUS_CHUNK_COLLECTION",
            COLLECTION_DOCUMENT_CHUNKS,
        ),
        metric_type: str = "COSINE",
    ) -> None:
        """Initialize Milvus client for document chunk index."""
        if self._initialized:
            return

        self._db_path = db_path
        self._collection_name = collection_name
        self._metric_type = metric_type
        self._client: Optional[MilvusClient] = None

        try:
            self._client = MilvusClient(db_path)
        except Exception as exc:
            logger.error("Milvus chunk-index init error: %s", exc)
            self._client = None

        self._initialized = True

    @property
    def is_available(self) -> bool:
        """Return whether Milvus client is ready for operations."""
        return self._client is not None

    @staticmethod
    def _normalize_source(source_file: Any) -> str:
        """Normalize source path/reference."""
        return str(source_file or "").strip()

    @staticmethod
    def _stable_id(
        source_file: str,
        chunk_index: int,
        chunk_text: str,
    ) -> int:
        """Build stable int64 identifier for chunk record."""
        payload = f"{source_file}|{chunk_index}|{chunk_text}".encode("utf-8")
        digest = hashlib.sha1(payload).hexdigest()
        raw_value = int(digest[:16], 16)
        stable = raw_value % INT64_MAX
        return stable or 1

    def _has_collection(self) -> bool:
        """Check whether chunk collection exists."""
        if not self._client:
            return False

        try:
            return self._client.has_collection(collection_name=self._collection_name)
        except Exception as exc:
            logger.error("Milvus has_collection error: %s", exc)
            return False

    def _drop_collection(self) -> None:
        """Drop chunk collection when it exists."""
        if not self._client:
            return

        try:
            if self._has_collection():
                self._client.drop_collection(collection_name=self._collection_name)
        except Exception as exc:
            logger.error("Milvus drop_collection error: %s", exc)

    def _create_collection(self, dimension: int) -> bool:
        """Create chunk collection with provided embedding dimension."""
        if not self._client:
            return False

        try:
            self._client.create_collection(
                collection_name=self._collection_name,
                dimension=max(1, int(dimension)),
                metric_type=self._metric_type,
            )
            return True
        except Exception as exc:
            logger.error("Milvus create_collection error: %s", exc)
            return False

    def sync_chunks(self, rows: List[Dict[str, Any]]) -> int:
        """
        Replace chunk collection content with pre-vectorized rows.

        Expected row fields:
        - source_file
        - chunk_text
        - vector
        Optional row fields:
        - chunk_index
        - word_start
        - word_end
        """
        if not self._client or not rows:
            return 0

        prepared: List[Dict[str, Any]] = []
        for item in rows:
            source_file = self._normalize_source(item.get("source_file"))
            chunk_text = str(item.get("chunk_text") or "").strip()
            raw_vector = item.get("vector")

            if not source_file or not chunk_text or raw_vector is None:
                continue

            vector = np.asarray(raw_vector, dtype=np.float32).tolist()
            if not vector:
                continue

            chunk_index = int(item.get("chunk_index") or 0)
            word_start = int(item.get("word_start") or 0)
            word_end = int(item.get("word_end") or 0)

            prepared.append(
                {
                    "id": self._stable_id(
                        source_file=source_file,
                        chunk_index=chunk_index,
                        chunk_text=chunk_text,
                    ),
                    "vector": vector,
                    "source_file": source_file,
                    "chunk_text": chunk_text,
                    "chunk_index": chunk_index,
                    "word_start": word_start,
                    "word_end": word_end,
                }
            )

        if not prepared:
            return 0

        dimension = len(prepared[0]["vector"])

        self._drop_collection()
        if not self._create_collection(dimension=dimension):
            return 0

        try:
            self._client.insert(collection_name=self._collection_name, data=prepared)
            self._client.load_collection(collection_name=self._collection_name)
            return len(prepared)
        except Exception as exc:
            logger.error("Milvus chunk insert/load error: %s", exc)
            return 0

    def search_chunks(
        self,
        query_vectors: List[List[float]],
        top_k: int = 20,
        source_filter: Optional[set[str]] = None,
    ) -> List[Dict[str, Any]]:
        """Search nearest document chunks for provided query vectors."""
        if not self._client or not query_vectors:
            return []

        if not self._has_collection():
            return []

        try:
            results = self._client.search(
                collection_name=self._collection_name,
                data=query_vectors,
                limit=max(1, int(top_k)),
                search_params={"metric_type": self._metric_type},
                output_fields=DOCUMENT_CHUNK_OUTPUT_FIELDS,
            )
        except Exception as exc:
            logger.error("Milvus chunk search error: %s", exc)
            return []

        filter_set = {
            self._normalize_source(item)
            for item in (source_filter or set())
            if self._normalize_source(item)
        }

        merged: Dict[tuple[str, int, str], Dict[str, Any]] = {}
        for per_query in results:
            for result in per_query:
                entity = result.get("entity", {})
                source_file = self._normalize_source(entity.get("source_file"))
                if not source_file:
                    continue

                if filter_set and source_file not in filter_set:
                    continue

                chunk_text = str(entity.get("chunk_text") or "").strip()
                if not chunk_text:
                    continue

                chunk_index = int(entity.get("chunk_index") or 0)
                score = float(result.get("distance") or 0.0)
                key = (source_file, chunk_index, chunk_text)

                candidate = {
                    "source_file": source_file,
                    "chunk_text": chunk_text,
                    "chunk_index": chunk_index,
                    "word_start": int(entity.get("word_start") or 0),
                    "word_end": int(entity.get("word_end") or 0),
                    "distance": score,
                }

                existing = merged.get(key)
                if existing is None or score > existing["distance"]:
                    merged[key] = candidate

        return sorted(
            merged.values(),
            key=lambda item: item.get("distance", 0.0),
            reverse=True,
        )

