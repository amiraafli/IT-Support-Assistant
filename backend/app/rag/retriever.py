
"""Retrieval et reranking des tickets historiques."""

import ast
from functools import lru_cache

import chromadb
from pydantic import BaseModel
from sentence_transformers import SentenceTransformer, CrossEncoder

from app.config import settings


# Modèle utilisé pour le reranking
RERANKER_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"


class TicketMatch(BaseModel):
    """Un ticket historique retrouvé."""

    ticket_id: str
    title: str
    category: str
    type: str
    priority: str
    solution: str
    tags: list[str]
    similarity: float
    rerank_score: float | None = None


def _parse_tags(raw: str) -> list[str]:
    try:
        value = ast.literal_eval(raw)
        return [str(t) for t in value] if isinstance(value, list) else [str(value)]
    except (ValueError, SyntaxError):
        return [raw] if raw else []


def _clean(value: str | None) -> str:
    return "" if value is None or value.strip().lower() == "nan" else value


def _to_match(
    ticket_id: str,
    metadata: dict,
    similarity: float,
    rerank_score: float | None = None,
) -> TicketMatch:
    return TicketMatch(
        ticket_id=ticket_id,
        title=_clean(metadata.get("title")),
        category=_clean(metadata.get("category")),
        type=_clean(metadata.get("type")),
        priority=_clean(metadata.get("priority")),
        solution=_clean(metadata.get("solution")),
        tags=_parse_tags(metadata.get("tags", "")),
        similarity=round(float(similarity), 4),
        rerank_score=(
            round(float(rerank_score), 4)
            if rerank_score is not None
            else None
        ),
    )


class TicketRetriever:

    def __init__(
        self,
        chroma_path: str,
        collection_name: str,
        embedding_model: str,
    ):
        # Modèle d'embeddings existant
        self.model = SentenceTransformer(embedding_model)

        # Collection ChromaDB existante
        self.client = chromadb.PersistentClient(path=chroma_path)
        self.collection = self.client.get_collection(name=collection_name)

        # Deuxième modèle : Cross-Encoder
        self.reranker = CrossEncoder(
            RERANKER_MODEL,
            device="cpu",
            max_length=512,
        )

    def count(self) -> int:
        return self.collection.count()

    def search(
        self,
        query: str,
        top_k: int = 5,
        category: str | None = None,
        min_similarity: float = 0.0,
        candidate_k: int = 20,
    ) -> list[TicketMatch]:

        # 1. Recherche vectorielle : récupérer les candidats
        query_embedding = self.model.encode([query])[0]

        # On récupère davantage de tickets que le nombre final souhaité
        n_candidates = min(
            max(candidate_k, top_k),
            self.collection.count(),
        )

        if n_candidates == 0:
            return []

        results = self.collection.query(
            query_embeddings=[query_embedding.tolist()],
            n_results=n_candidates,
            where={"category": category} if category else None,
            include=["metadatas", "distances", "documents"],
        )

        # 2. Préparer les tickets candidats
        candidates = []

        ids = results["ids"][0]
        metadatas = results["metadatas"][0]
        distances = results["distances"][0]
        documents = results["documents"][0]

        for ticket_id, metadata, distance, document in zip(
            ids, metadatas, distances, documents
        ):
            similarity = 1 - distance

            if similarity < min_similarity:
                continue

            ticket = _to_match(
                ticket_id=ticket_id,
                metadata=metadata,
                similarity=similarity,
            )

            # Texte utilisé par le Cross-Encoder
            ticket_text = (
                f"Title: {_clean(metadata.get('title'))}\n"
                f"Description: {_clean(metadata.get('description'))}\n"
                f"Content: {_clean(document)}\n"
                f"Category: {ticket.category}\n"
                f"Type: {ticket.type}\n"
                f"Solution: {ticket.solution}\n"
                f"Tags: {' '.join(ticket.tags)}"
            )

            candidates.append((ticket, ticket_text))

        if not candidates:
            return []

        # 3. Reranking : comparer directement question et ticket
        pairs = [
            (query, ticket_text)
            for _, ticket_text in candidates
        ]

        scores = self.reranker.predict(
            pairs,
            batch_size=8,
            show_progress_bar=False,
        )

        # 4. Associer les scores aux tickets
        reranked = []

        for (ticket, _), score in zip(candidates, scores):
            ticket.rerank_score = round(float(score), 4)
            reranked.append(ticket)

        # 5. Trier par score de reranking décroissant
        reranked.sort(
            key=lambda ticket: ticket.rerank_score,
            reverse=True,
        )

        # 6. Retourner les meilleurs tickets
        return reranked[:top_k]

    def get_ticket(self, ticket_id: str) -> TicketMatch | None:
        result = self.collection.get(ids=[str(ticket_id)])

        if not result["ids"]:
            return None

        return _to_match(
            result["ids"][0],
            result["metadatas"][0],
            1.0,
        )

    @staticmethod
    def build_context(matches: list[TicketMatch]) -> str:
        context = ""

        for i, m in enumerate(matches):
            context += f"""
--- Historical Ticket {i + 1} ---

Title: {m.title}
Category: {m.category}
Type: {m.type}
Priority: {m.priority}
Solution: {m.solution}
Tags: {m.tags}
"""

        return context


@lru_cache(maxsize=1)
def get_retriever() -> TicketRetriever:
    """Singleton : les deux modèles et ChromaDB sont chargés une seule fois."""

    return TicketRetriever(
        chroma_path=settings.chroma_path,
        collection_name=settings.chroma_collection,
        embedding_model=settings.embedding_model,
    )
