"""
Minimal graph database adapter.

The upstream project expects `databases.graph_db.ArchiveGraphSearcher`.
In this repo, the Django endpoint `/chat/ask/` already serves answers via
`graph_engine.run_query`. For the FastAPI server (`run_api.py`) we provide
compatible stubs so the app can start and basic query endpoints can work.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from .gallery_db import GalleryRepository


@dataclass
class ArchiveGraphSearcher:
    """
    Compatibility layer for graph-related endpoints.

    If you later restore a real Neo4j-backed implementation, keep these method
    signatures (they are used by `api/app.py`, `databases/graph_init.py`,
    and `databases/milvus_init.py`).
    """

    def get_visualization_data(
        self,
        limit: int = 500,
        offset: int = 0,
        search: str = "",
        entity_name: str = "",
        relation_type: str = "",
        **_: Any,
    ) -> Dict[str, Any]:
        """
        Return graph nodes/edges for visualization.

        Lightweight implementation based on gallery cards stored in SQLite.
        (If you later plug Neo4j, replace this with real graph querying.)
        """
        safe_limit = max(1, min(int(limit or 0), 5000))
        safe_offset = max(0, int(offset or 0))

        repo = GalleryRepository()
        cards = repo.list_document_cards(limit=safe_limit, offset=safe_offset, search=search or "")

        nodes_by_id: Dict[str, Dict[str, Any]] = {}
        edges: List[Dict[str, Any]] = []

        def add_node(node_id: str, label: str, ntype: str) -> None:
            if node_id in nodes_by_id:
                return
            nodes_by_id[node_id] = {"id": node_id, "label": label, "type": ntype}

        def add_edge(
            source: str,
            target: str,
            rel_type: str,
            object_name: str,
            subject_name: str,
            sources: Optional[List[str]] = None,
            object_type: str = "entity",
            subject_type: str = "entity",
        ) -> None:
            edges.append(
                {
            "source": source,
            "target": target,
                    "relation_type": rel_type,
            "object_name": object_name,
            "subject_name": subject_name,
            "object_type": object_type,
            "subject_type": subject_type,
                    "sources": sources or [],
                }
            )

        for card in cards:
            card_id = int(card.get("id") or 0)
            title = str(card.get("title") or "").strip() or f"Card {card_id}"
            short_desc = str(card.get("short_description") or "").strip()
            status = str(card.get("status") or "pending").strip() or "pending"
            source_ref = str(card.get("source") or "").strip()
            sources = [source_ref] if source_ref else []

            doc_node = f"doc:{card_id}"
            add_node(doc_node, title, "document")

            status_node = f"status:{status}"
            add_node(status_node, status, "status")
            add_edge(
                source=doc_node,
                target=status_node,
                rel_type="record status",
                object_name=title,
                subject_name=status,
                sources=sources,
                object_type="document",
                subject_type="status",
            )

            if short_desc:
                desc_node = f"desc:{card_id}"
                label = short_desc if len(short_desc) <= 80 else short_desc[:79] + "…"
                add_node(desc_node, label, "text")
                add_edge(
                    source=doc_node,
                    target=desc_node,
                    rel_type="short description",
                    object_name=title,
                    subject_name=label,
                    sources=sources,
                    object_type="document",
                    subject_type="text",
                )

        # Basic filtering by entity_name / relation_type if provided
        if entity_name:
            needle = str(entity_name).strip().lower()
            edges = [
                e
                for e in edges
                if needle in str(e.get("object_name", "")).lower()
                or needle in str(e.get("subject_name", "")).lower()
            ]
        if relation_type:
            rneedle = str(relation_type).strip().lower()
            edges = [e for e in edges if rneedle in str(e.get("relation_type", "")).lower()]

        return {
            "nodes": list(nodes_by_id.values()),
            "edges": edges,
            "total_edges": len(edges),
            "limit": safe_limit,
            "offset": safe_offset,
            "search": str(search or "") if search else None,
            "entity_name": str(entity_name or "") if entity_name else None,
            "relation_type": str(relation_type or "") if relation_type else None,
        }

    def get_source_graph_details(self, source: str, limit: int = 2000, **_: Any) -> Dict[str, Any]:
        """Return relations for a given source reference based on gallery cards."""
        safe_source = str(source or "").strip()
        if not safe_source:
            return {"abstract_relations": [], "object_names": [], "subject_names": [], "relations": [], "total_relations": 0}

        repo = GalleryRepository()
        # Crude: scan recent cards and match by exact source string
        cards = repo.list_document_cards(limit=500, offset=0, search=safe_source)
        relations: List[Dict[str, Any]] = []
        object_names: List[str] = []
        subject_names: List[str] = []

        for card in cards:
            if str(card.get("source") or "").strip() != safe_source:
                continue
            title = str(card.get("title") or "").strip()
            if title:
                object_names.append(title)
            status = str(card.get("status") or "pending").strip()
            if status:
                subject_names.append(status)
                relations.append(
                    {
                        "object_name": title,
                        "relation": "HAS_RELATION",
                        "relation_type": "record status",
                        "subject_name": status,
                        "object_type": "document",
                        "subject_type": "status",
                        "sources": [safe_source],
                    }
                )
            desc = str(card.get("short_description") or "").strip()
            if desc:
                label = desc if len(desc) <= 180 else desc[:179] + "…"
                subject_names.append(label)
                relations.append(
                    {
                        "object_name": title,
                        "relation": "HAS_RELATION",
                        "relation_type": "short description",
                        "subject_name": label,
                        "object_type": "document",
                        "subject_type": "text",
                        "sources": [safe_source],
                        "evidence": label[:180],
                    }
                )

        relations = relations[: max(1, min(int(limit or 0), 5000))]

        return {
            "abstract_relations": [],
            "object_names": sorted({x for x in object_names if x}),
            "subject_names": sorted({x for x in subject_names if x}),
            "relations": relations,
            "total_relations": len(relations),
        }

    def upsert_triplets(self, triplets: List[Dict[str, Any]]) -> Dict[str, Any]:
        # Accept payload and report success without persistence.
        return {"upserted": len(triplets or []), "skipped": 0}

    def get_abstract_relation_templates(self, limit: int = 4000) -> List[Dict[str, str]]:
        # Used by milvus_init; return empty list in stub mode.
        return []

    # ---- helpers used by milvus_init / graph_init ----
    @staticmethod
    def _normalize_pattern_label(value: Optional[str], fallback: str) -> str:
        cleaned = str(value or "").strip()
        return cleaned if cleaned else fallback

    @staticmethod
    def _pattern_text(key: Tuple[str, str, str]) -> str:
        obj, rel, subj = key
        return f"{obj} -[{rel}]-> {subj}"

