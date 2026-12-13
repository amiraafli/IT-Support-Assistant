"""Configuration centralisée (lue depuis backend/.env)."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BACKEND_DIR / ".env")


def _resolve(path: str) -> str:
    """Chemins relatifs résolus depuis backend/ (et non depuis le dossier courant)."""
    p = Path(path)
    return str(p if p.is_absolute() else (BACKEND_DIR / p).resolve())


@dataclass(frozen=True)
class Settings:
    chroma_path: str = _resolve(os.getenv("CHROMA_PATH", "../data/chroma_db"))
    chroma_collection: str = os.getenv("CHROMA_COLLECTION", "it_tickets_cosine")
    embedding_model: str = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
    ollama_base_url: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1")
    llm_model: str = os.getenv("LLM_MODEL", "llama3.2")
    top_k: int = int(os.getenv("TOP_K", "5"))
    min_similarity: float = float(os.getenv("MIN_SIMILARITY", "0.35"))
    min_rerank_score: float = float(os.getenv("MIN_RERANK_SCORE", "1.0"))
    # Performances (LLM sur CPU) : contexte compact et réponse bornée
    max_solution_chars: int = int(os.getenv("MAX_SOLUTION_CHARS", "400"))
    max_answer_tokens: int = int(os.getenv("MAX_ANSWER_TOKENS", "300"))
    ollama_keep_alive: str = os.getenv("OLLAMA_KEEP_ALIVE", "30m")



settings = Settings()
