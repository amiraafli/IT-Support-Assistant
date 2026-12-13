
"""Test de l'agent avec recherche vectorielle + reranking."""

import sys

from app.agent import SupportDeps, support_agent
from app.rag import get_retriever

question = " ".join(sys.argv[1:]) or "I cannot connect to the VPN"

print(f"\nQUESTION : {question}")

deps = SupportDeps(retriever=get_retriever())

result = support_agent.run_sync(
    question,
    deps=deps,
)

print("\n--- Réponse finale de l'agent ---")
print(result.output)

print("\n--- État du contrôle de pertinence ---")
print(f"Fallback activé : {deps.force_fallback}")
