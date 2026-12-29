"""
Configuration module for Groq (OpenAI compatible) and application credentials.
Optimized to force Groq base URL and prevent OpenAI redirect errors.
""" 
import os
from pathlib import Path
from typing import Final, List, Optional
from dotenv import load_dotenv

def _load_env() -> None:
    """Load environment variables from .env file."""
    # 1. Түз эле тамырдагы файлды текшеребиз
    root_env = Path(__file__).resolve().parents[3] / '.env'
    # 2. Кызматтык папкадагы файлды текшеребиз
    service_env = Path(__file__).parent.parent / '.env'
    
    if service_env.exists():
        load_dotenv(dotenv_path=service_env, override=True)
    elif root_env.exists():
        load_dotenv(dotenv_path=root_env, override=True)
    else:
        load_dotenv()

# Инициализация
_load_env()

def _get_int_env(name: str, default: int, min_value: int = 0) -> int:
    raw_value = os.environ.get(name)
    if raw_value is None: return default
    try:
        parsed = int(raw_value)
    except ValueError: return default
    return max(min_value, parsed)

# --- RAG PARAMETERS ---
RAG_FULL_SOURCE_DOCS_K = _get_int_env("RAG_FULL_SOURCE_DOCS_K", 2)
RAG_CONCRETE_TRIPLETS_LIMIT = _get_int_env("RAG_CONCRETE_TRIPLETS_LIMIT", 0)
RAG_VECTOR_SEARCH_TOP_K = _get_int_env("RAG_VECTOR_SEARCH_TOP_K", 80)
RAG_VECTOR_SOURCE_RANK_START = _get_int_env("RAG_VECTOR_SOURCE_RANK_START", 6)
RAG_VECTOR_SOURCE_RANK_END = _get_int_env("RAG_VECTOR_SOURCE_RANK_END", 10)
RAG_VECTOR_SOURCE_CHUNKS_K = _get_int_env("RAG_VECTOR_SOURCE_CHUNKS_K", 5)
RAG_VECTOR_GLOBAL_CHUNKS_K = _get_int_env("RAG_VECTOR_GLOBAL_CHUNKS_K", 5)
RAG_VECTOR_CHUNK_WORDS = _get_int_env("RAG_VECTOR_CHUNK_WORDS", 50)
RAG_VECTOR_CHUNK_OVERLAP = _get_int_env("RAG_VECTOR_CHUNK_OVERLAP", 10)
RAG_VECTOR_MAX_CHUNKS_PER_DOC = _get_int_env("RAG_VECTOR_MAX_CHUNKS_PER_DOC", 120)

ConfigValue = Optional[str]

# --- GROQ / OpenAI-compatible key ---
# Set a valid Groq key via env or .env file:
#   OPENAI_API_KEY=gsk_...
#
# (We intentionally do NOT hardcode a default key here.)
OPENAI_API_KEY: Final[ConfigValue] = os.environ.get("OPENAI_API_KEY")

# Биз OpenAI'ге эмес, ГРОККО бара жатканыбызды мажбурлап айтабыз:
OPENAI_BASE_URL: Final[str] = "https://api.groq.com/openai/v1"
OPENAI_MODEL_NANO: Final[str] = "llama-3.3-70b-versatile"

# ---------------------------------------

# Neo4j
NEO4J_URI = os.environ.get("NEO4J_URI")
NEO4J_USER = os.environ.get("NEO4J_USER")
NEO4J_PASSWORD = os.environ.get("NEO4J_PASSWORD")
NEO4J_DATABASE = os.environ.get("NEO4J_DATABASE")

# Milvus
MILVUS_DB_PATH = os.environ.get("MILVUS_DB_PATH", "milvus_archive_gpt.db")
MILVUS_ABSTRACT_COLLECTION = os.environ.get("MILVUS_ABSTRACT_COLLECTION", "abstract_triplet_templates")
MILVUS_CHUNK_COLLECTION = os.environ.get("MILVUS_CHUNK_COLLECTION", "document_chunks")

# Gallery
GALLERY_DB_PATH = os.environ.get(
    "GALLERY_DB_PATH",
    str(Path(__file__).resolve().parents[1] / "databases" / "gallery.db"),
)

# Embedding (Акысыз модель)
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")

def concat_query_and_doc(query: str, doc_data: List[str]) -> str:
    doc_text = "\n".join(doc_data)
    return f"Question: {query}\n\nDocument:\n{doc_text}"