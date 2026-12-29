"""
Milvus initialization utility for abstract graph triplet templates.

This script pre-vectorizes abstract relation templates from Neo4j graph
and stores them in a dedicated Milvus collection. It is used to speed up
`search_by_abstract_relations` by avoiding full template re-encoding on
each query.

Usage examples:
    python -m databases.milvus_init
    python -m databases.milvus_init --limit 2000
    python -m databases.milvus_init --verify-search
"""

import argparse
import logging
from typing import Any, Dict, List, Tuple

from aitools import embedder
from confs import config
from .graph_db import ArchiveGraphSearcher
from .milvus_db import (
    MilvusAbstractTripletIndex,
)


logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

DEFAULT_MILVUS_DB_PATH = config.MILVUS_DB_PATH
DEFAULT_TEMPLATE_LIMIT = 4000
DEFAULT_VERIFY_TOP_K = 5


def _collect_template_keys(limit: int) -> List[Tuple[str, str, str]]:
    """Collect normalized abstract template keys from graph storage."""
    searcher = ArchiveGraphSearcher()
    raw_templates = searcher.get_abstract_relation_templates(limit=limit)

    keys: List[Tuple[str, str, str]] = []
    seen: set[Tuple[str, str, str]] = set()

    for item in raw_templates:
        key = (
            ArchiveGraphSearcher._normalize_pattern_label(
                item.get("object"),
                "entity",
            ),
            ArchiveGraphSearcher._normalize_pattern_label(
                item.get("relation_type"),
                "related to",
            ),
            ArchiveGraphSearcher._normalize_pattern_label(
                item.get("subject"),
                "entity",
            ),
        )
        if key in seen:
            continue
        seen.add(key)
        keys.append(key)

    return keys


def _build_sync_rows(
    template_keys: List[Tuple[str, str, str]],
    vectors: List[Any],
) -> List[Dict[str, Any]]:
    """Build Milvus rows for abstract template sync."""
    rows: List[Dict[str, Any]] = []

    for index, key in enumerate(template_keys):
        rows.append(
            {
                "object": key[0],
                "relation_type": key[1],
                "subject": key[2],
                "template_key": MilvusAbstractTripletIndex.build_template_key(
                    key[0],
                    key[1],
                    key[2],
                ),
                "vector": vectors[index].tolist(),
            }
        )

    return rows


def sync_abstract_templates_to_milvus(
    *,
    db_path: str,
    collection_name: str,
    limit: int,
) -> int:
    """Sync abstract template embeddings from graph to Milvus collection."""
    template_keys = _collect_template_keys(limit=limit)
    if not template_keys:
        logger.warning("No abstract templates found in graph.")
        return 0

    texts = [ArchiveGraphSearcher._pattern_text(key) for key in template_keys]

    embedder_instance = embedder.QueryEmbedder()
    vectors = embedder_instance.encode_retrieval_documents(texts)
    if not vectors:
        logger.warning("Embedding generation returned no vectors.")
        return 0

    rows = _build_sync_rows(template_keys=template_keys, vectors=vectors)

    index = MilvusAbstractTripletIndex(
        db_path=db_path,
        collection_name=collection_name,
    )
    if not index.is_available:
        logger.error("Milvus template index is unavailable.")
        return 0

    inserted = index.sync_templates(rows)
    logger.info(
        "Synced abstract templates to Milvus: %s/%s",
        inserted,
        len(rows),
    )
    return inserted


def verify_milvus_template_search(
    *,
    db_path: str,
    collection_name: str,
    top_k: int,
) -> None:
    """Run a small retrieval probe against the Milvus template index."""
    template_keys = _collect_template_keys(limit=max(20, top_k * 4))
    if not template_keys:
        logger.warning("No templates available for verification query.")
        return

    probe_keys = template_keys[: min(3, len(template_keys))]
    probe_texts = [ArchiveGraphSearcher._pattern_text(key) for key in probe_keys]

    embedder_instance = embedder.QueryEmbedder()
    probe_vectors = [
        item.tolist()
        for item in embedder_instance.encode_retrieval_queries(probe_texts)
    ]

    index = MilvusAbstractTripletIndex(
        db_path=db_path,
        collection_name=collection_name,
    )
    if not index.is_available:
        logger.error("Milvus template index is unavailable for verification.")
        return

    ranked = index.search_templates(
        query_vectors=probe_vectors,
        top_k=max(1, top_k),
    )

    logger.info("Milvus verification returned %s templates", len(ranked))
    for item in ranked[: max(1, top_k)]:
        logger.info(
            "template=%s score=%.4f",
            item.get("template_key"),
            float(item.get("distance") or 0.0),
        )


def main() -> None:
    """CLI entrypoint for abstract-template Milvus sync."""
    parser = argparse.ArgumentParser(
        description="Sync abstract graph templates into Milvus index"
    )
    parser.add_argument(
        "--db-path",
        default=DEFAULT_MILVUS_DB_PATH,
        help="Path to Milvus database file",
    )
    parser.add_argument(
        "--collection",
        default=config.MILVUS_ABSTRACT_COLLECTION,
        help="Milvus collection name for abstract templates",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=DEFAULT_TEMPLATE_LIMIT,
        help="Maximum number of abstract templates to sync",
    )
    parser.add_argument(
        "--verify-search",
        action="store_true",
        help="Run verification search after sync",
    )
    parser.add_argument(
        "--verify-top-k",
        type=int,
        default=DEFAULT_VERIFY_TOP_K,
        help="Top-k size for verification probe",
    )

    args = parser.parse_args()

    inserted = sync_abstract_templates_to_milvus(
        db_path=args.db_path,
        collection_name=args.collection,
        limit=max(1, args.limit),
    )

    if inserted <= 0:
        raise SystemExit(1)

    if args.verify_search:
        verify_milvus_template_search(
            db_path=args.db_path,
            collection_name=args.collection,
            top_k=max(1, args.verify_top_k),
        )


if __name__ == "__main__":
    main()
