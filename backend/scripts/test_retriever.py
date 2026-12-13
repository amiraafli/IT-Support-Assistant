"""Étape 2 : vérifie que le RAG existant fonctionne hors notebook.

Depuis backend/ :
    python -m scripts.test_retriever
Doit retrouver les mêmes tickets que le notebook 03 (12619, 5985, 10265, 273, 13858).
"""

from app.rag import get_retriever

retriever = get_retriever()
print("Tickets dans ChromaDB :", retriever.count())

for m in retriever.search("I forgot my password", top_k=5):
    print(f"{m.ticket_id:>6} | {m.similarity:.4f} | {m.category:<18} | {m.title} | {m.solution}")
