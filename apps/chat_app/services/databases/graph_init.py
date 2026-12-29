"""
Neo4j graph database initialization module.

This module loads documents from a folder and upserts deterministic
triplets into Neo4j for graph retrieval.

Usage:
    python -m databases.graph_init
"""

import argparse
import logging
import re
import sys
import zipfile
from pathlib import Path
from typing import Any, Dict, Final, List
from xml.etree import ElementTree as ET

# Add parent directory to path for direct module execution.
sys.path.insert(0, str(Path(__file__).parent.parent))

from confs import config
from .graph_db import ArchiveGraphSearcher
from aitools import embedder
from . import milvus_db


logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

DEFAULT_DOCUMENTS_DIR: Final[str] = "test_data/documents"
MAX_CHUNKS_PER_DOC: Final[int] = 18
MAX_CHUNK_CHARS: Final[int] = 520
DEFAULT_VECTOR_CHUNK_WORDS: Final[int] = config.RAG_VECTOR_CHUNK_WORDS
DEFAULT_VECTOR_CHUNK_OVERLAP: Final[int] = config.RAG_VECTOR_CHUNK_OVERLAP
DEFAULT_VECTOR_MAX_CHUNKS_PER_DOC: Final[int] = (
    config.RAG_VECTOR_MAX_CHUNKS_PER_DOC
)

TEXT_FILE_EXTENSIONS: Final[set[str]] = {
    ".txt",
    ".md",
    ".markdown",
    ".log",
    ".rst",
    ".csv",
    ".tsv",
    ".json",
    ".yaml",
    ".yml",
    ".xml",
}
READABLE_DOCUMENT_EXTENSIONS: Final[set[str]] = (
    set(TEXT_FILE_EXTENSIONS) | {".docx", ".pdf"}
)
DOCX_WORD_NAMESPACE: Final[str] = (
    "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
)


def _iter_document_files(path: str) -> List[Path]:
    """List all files in a directory recursively."""
    directory = Path(path).expanduser()
    if not directory.exists() or not directory.is_dir():
        raise FileNotFoundError(f"Documents directory not found: {path}")

    return sorted(file for file in directory.rglob("*") if file.is_file())


def _read_text_file(file_path: Path) -> str:
    """Read text file with a small set of fallback encodings."""
    for encoding in ("utf-8", "utf-8-sig", "cp1251", "cp866"):
        try:
            return file_path.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue
    return ""


def _read_docx_file(file_path: Path) -> str:
    """Extract plain text paragraphs from DOCX file."""
    try:
        with zipfile.ZipFile(file_path) as archive:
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
    except Exception:
        return ""


def _read_pdf_file(file_path: Path) -> str:
    """Extract plain text from PDF pages."""
    try:
        from pypdf import PdfReader

        reader = PdfReader(str(file_path))
        parts: List[str] = []
        for page in reader.pages:
            text = (page.extract_text() or "").strip()
            if text:
                parts.append(text)
        return "\n\n".join(parts)
    except Exception:
        return ""


def _read_document_text(file_path: Path) -> str:
    """Read text from supported document formats."""
    suffix = file_path.suffix.lower()
    if suffix in TEXT_FILE_EXTENSIONS:
        return _read_text_file(file_path)
    if suffix == ".docx":
        return _read_docx_file(file_path)
    if suffix == ".pdf":
        return _read_pdf_file(file_path)
    return ""


def _split_text_chunks(
    text: str,
    max_chunks: int,
    max_chars: int = MAX_CHUNK_CHARS,
) -> List[str]:
    """Split long document text into compact chunks for graph nodes."""
    paragraphs = [
        block.strip()
        for block in re.split(r"\n\s*\n+", text)
        if block.strip()
    ]

    if len(paragraphs) > max_chunks and max_chunks > 1:
        # Sample paragraphs across the full document to avoid head-only bias.
        last_index = len(paragraphs) - 1
        sampled_indices = {
            round(i * last_index / (max_chunks - 1))
            for i in range(max_chunks)
        }
        selected_paragraphs = [
            paragraphs[index]
            for index in sorted(sampled_indices)
        ]
    else:
        selected_paragraphs = paragraphs

    chunks: List[str] = []
    for paragraph in selected_paragraphs:
        if len(chunks) >= max_chunks:
            break

        if len(paragraph) <= max_chars:
            chunks.append(paragraph)
            continue

        sentences = [
            sentence.strip()
            for sentence in re.split(r"(?<=[.!?])\s+", paragraph)
            if sentence.strip()
        ]

        part = ""
        for sentence in sentences:
            if len(chunks) >= max_chunks:
                break
            candidate = sentence if not part else f"{part} {sentence}"
            if len(candidate) <= max_chars:
                part = candidate
                continue
            if part:
                chunks.append(part)
            part = sentence[:max_chars]

        if len(chunks) >= max_chunks:
            break
        if part:
            chunks.append(part)

    if not chunks and text.strip():
        chunks.append(text.strip()[:max_chars])

    return chunks[:max_chunks]


def _document_file_to_triplets(
    file_path: Path,
    max_chunks_per_doc: int,
) -> List[Dict[str, Any]]:
    """Convert one document file into deterministic graph triplets."""
    source_file = str(file_path)
    folder_name = str(file_path.parent)
    file_name = file_path.name
    doc_name = file_path.stem.replace("_", " ").strip() or file_name

    triplets: List[Dict[str, Any]] = [
        {
            "object": "document_folder",
            "object_name": folder_name,
            "relation": "HAS_RELATION",
            "relation_type": "contains file",
            "subject": "document",
            "subject_name": file_name,
            "source_file": source_file,
        },
        {
            "object": "document",
            "object_name": file_name,
            "relation": "HAS_RELATION",
            "relation_type": "document title",
            "subject": "title",
            "subject_name": doc_name,
            "source_file": source_file,
        },
    ]

    suffix = file_path.suffix.lower()
    if suffix not in READABLE_DOCUMENT_EXTENSIONS:
        triplets.append(
            {
                "object": "document",
                "object_name": file_name,
                "relation": "HAS_RELATION",
                "relation_type": "file format",
                "subject": "format",
                "subject_name": suffix or "unknown",
                "source_file": source_file,
            }
        )
        return triplets

    text = _read_document_text(file_path)
    if not text.strip():
        triplets.append(
            {
                "object": "document",
                "object_name": file_name,
                "relation": "HAS_RELATION",
                "relation_type": "content status",
                "subject": "status",
                "subject_name": "empty or unreadable",
                "source_file": source_file,
            }
        )
        return triplets

    chunks = _split_text_chunks(
        text=text,
        max_chunks=max_chunks_per_doc,
    )
    for chunk in chunks:
        triplets.append(
            {
                "object": "document",
                "object_name": file_name,
                "relation": "HAS_RELATION",
                "relation_type": "contains fragment",
                "subject": "text",
                "subject_name": chunk,
                "source_file": source_file,
                "evidence": chunk[:180],
            }
        )

    return triplets


def _split_text_word_chunks(
    text: str,
    chunk_words: int,
    overlap_words: int,
    max_chunks: int,
) -> List[Dict[str, Any]]:
    """Split document text into word chunks with fixed overlap."""
    words = [item for item in re.split(r"\s+", text.strip()) if item]
    if not words:
        return []

    chunk_size = max(1, int(chunk_words))
    overlap = max(0, int(overlap_words))
    step = max(1, chunk_size - overlap)
    limit = max(1, int(max_chunks))

    chunks: List[Dict[str, Any]] = []
    start = 0
    while start < len(words) and len(chunks) < limit:
        end = min(len(words), start + chunk_size)
        chunk_text = " ".join(words[start:end]).strip()
        if chunk_text:
            chunks.append(
                {
                    "chunk_text": chunk_text,
                    "word_start": start,
                    "word_end": end,
                    "chunk_index": len(chunks),
                }
            )

        if end >= len(words):
            break
        start += step

    return chunks


def _collect_document_chunk_rows(
    files: List[Path],
    chunk_words: int,
    overlap_words: int,
    max_chunks_per_doc: int,
) -> List[Dict[str, Any]]:
    """Collect raw document chunk rows before vectorization."""
    rows: List[Dict[str, Any]] = []

    for file_path in files:
        suffix = file_path.suffix.lower()
        if suffix not in READABLE_DOCUMENT_EXTENSIONS:
            continue

        text = _read_document_text(file_path)
        if not text.strip():
            continue

        chunks = _split_text_word_chunks(
            text=text,
            chunk_words=chunk_words,
            overlap_words=overlap_words,
            max_chunks=max_chunks_per_doc,
        )

        source_file = str(file_path)
        for chunk in chunks:
            rows.append(
                {
                    "source_file": source_file,
                    "chunk_text": chunk["chunk_text"],
                    "chunk_index": chunk["chunk_index"],
                    "word_start": chunk["word_start"],
                    "word_end": chunk["word_end"],
                }
            )

    return rows


def _sync_document_chunks_to_milvus(rows: List[Dict[str, Any]]) -> int:
    """Vectorize document chunks and replace Milvus chunk collection."""
    if not rows:
        logger.warning("No document chunks prepared for Milvus sync.")
        return 0

    index = milvus_db.MilvusDocumentChunkIndex()
    if not index.is_available:
        logger.warning("Milvus chunk index is unavailable.")
        return 0

    embedder_instance = embedder.QueryEmbedder()
    chunk_texts = [item["chunk_text"] for item in rows]
    vectors = embedder_instance.encode_retrieval_documents(chunk_texts)
    if not vectors:
        logger.warning("Chunk embedding generation returned no vectors.")
        return 0

    prepared: List[Dict[str, Any]] = []
    for row_index, item in enumerate(rows):
        prepared.append(
            {
                "source_file": item["source_file"],
                "chunk_text": item["chunk_text"],
                "chunk_index": item["chunk_index"],
                "word_start": item["word_start"],
                "word_end": item["word_end"],
                "vector": vectors[row_index].tolist(),
            }
        )

    inserted = index.sync_chunks(prepared)
    logger.info("Synced %s/%s document chunks to Milvus", inserted, len(prepared))
    return inserted


def initialize_from_documents_dir(
    path: str,
    max_chunks_per_doc: int = MAX_CHUNKS_PER_DOC,
    chunk_words: int = DEFAULT_VECTOR_CHUNK_WORDS,
    chunk_overlap_words: int = DEFAULT_VECTOR_CHUNK_OVERLAP,
    max_vector_chunks_per_doc: int = DEFAULT_VECTOR_MAX_CHUNKS_PER_DOC,
) -> int:
    """Initialize graph from all files in documents directory."""
    files = _iter_document_files(path)
    if not files:
        logger.warning("No files found in documents directory: %s", path)
        return 0

    triplets: List[Dict[str, Any]] = []
    for file_path in files:
        triplets.extend(
            _document_file_to_triplets(
                file_path=file_path,
                max_chunks_per_doc=max_chunks_per_doc,
            )
        )

    if not triplets:
        logger.warning("No triplets built from documents directory: %s", path)
        return 0

    chunk_rows = _collect_document_chunk_rows(
        files=files,
        chunk_words=max(1, chunk_words),
        overlap_words=max(0, chunk_overlap_words),
        max_chunks_per_doc=max(1, max_vector_chunks_per_doc),
    )

    searcher = ArchiveGraphSearcher()
    inserted = searcher.upsert_triplets(triplets)
    _sync_document_chunks_to_milvus(chunk_rows)
    logger.info(
        "Upserted %s graph rows from %s (%s files)",
        inserted,
        path,
        len(files),
    )
    return inserted


def run_smoke_query() -> None:
    """Run a lightweight retrieval check after initialization."""
    searcher = ArchiveGraphSearcher()
    probe_results = searcher.search_similar_records(["Сыдыкова"], top_k=3, lang="ru")
    logger.info("Smoke query returned %s records", len(probe_results))


def main() -> None:
    """Entry point for graph initialization utility."""
    parser = argparse.ArgumentParser(
        description="Initialize Neo4j graph only from documents directory"
    )
    parser.add_argument(
        "--documents-dir",
        default=DEFAULT_DOCUMENTS_DIR,
        help="Path to folder with document files",
    )
    parser.add_argument(
        "--max-chunks-per-doc",
        type=int,
        default=MAX_CHUNKS_PER_DOC,
        help="Maximum text fragments stored from each text document",
    )
    parser.add_argument(
        "--chunk-words",
        type=int,
        default=DEFAULT_VECTOR_CHUNK_WORDS,
        help="Word count for vector chunks synced to Milvus",
    )
    parser.add_argument(
        "--chunk-overlap-words",
        type=int,
        default=DEFAULT_VECTOR_CHUNK_OVERLAP,
        help="Word overlap between adjacent vector chunks",
    )
    parser.add_argument(
        "--max-vector-chunks-per-doc",
        type=int,
        default=DEFAULT_VECTOR_MAX_CHUNKS_PER_DOC,
        help="Maximum number of vector chunks generated per document",
    )
    parser.add_argument(
        "--smoke-check",
        action="store_true",
        help="Run a small graph retrieval query after initialization",
    )

    args = parser.parse_args()

    try:
        initialize_from_documents_dir(
            args.documents_dir,
            max_chunks_per_doc=max(1, args.max_chunks_per_doc),
            chunk_words=max(1, args.chunk_words),
            chunk_overlap_words=max(0, args.chunk_overlap_words),
            max_vector_chunks_per_doc=max(1, args.max_vector_chunks_per_doc),
        )

        if args.smoke_check:
            run_smoke_query()

    except Exception as exc:
        logger.error("Graph initialization error: %s", exc)
        sys.exit(1)


if __name__ == "__main__":
    main()
