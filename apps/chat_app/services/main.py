"""
Main entry point for ArchiveGPT System CLI.

This script provides command-line interface for testing
the RAG search functionality.
"""
import asyncio
import base64
import sys
from pathlib import Path

from .searchers.search import ArchiveGPTSearch


def main() -> None:
    """
    Run example RAG search queries.
    
    Demonstrates both text and document-based search capabilities.
    """
    searcher = ArchiveGPTSearch(top_k=1, n_llm_questions=2)
    
    # Check if document exists for testing
    doc_path = Path("pril-9-regl.pdf")
    
    if doc_path.exists():
        with open(doc_path, "rb") as f:
            document_base64 = base64.b64encode(f.read()).decode("utf-8")
        
        asyncio.run(searcher.get_response_from_doc(
            query="Извлеки ключевые архивные факты из этого документа",
            document_base64=document_base64,
            type='llm',
            lang='ru'
        ))
    else:
        # Fallback to text query
        asyncio.run(searcher.get_response(
            query="Какие архивные сведения есть о репрессированных в Оше?",
            type='llm',
            lang='ru'
        ))


if __name__ == "__main__":
    main()