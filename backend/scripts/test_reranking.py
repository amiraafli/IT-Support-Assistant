
from app.rag import get_retriever

retriever = get_retriever()

question = "My VPN connection is not working"

results = retriever.search(
    query=question,
    candidate_k=20,
    top_k=5,
)

print("\nQUESTION :", question)
print("\n===== TOP 5 APRÈS RERANKING =====")

for i, ticket in enumerate(results, start=1):
    print(f"\n--- Ticket {i} ---")
    print("ID :", ticket.ticket_id)
    print("Titre :", ticket.title)
    print("Similarité vectorielle :", ticket.similarity)
    print("Score reranking :", ticket.rerank_score)
    print("Solution :", ticket.solution)
