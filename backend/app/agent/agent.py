"""Agent PydanticAI de support IT.

Pipeline optimisé pour un LLM local sur CPU (un seul appel de rédaction) :
1. reformulation de la demande en requête de recherche anglaise (mini-appel, ~15 tokens générés) ;
2. recherche vectorielle avec le RAG existant (TicketRetriever, ~0,15 s) ;
3. rédaction de la réponse en un seul appel, les incidents similaires étant fournis
   dans les instructions (plus d'aller-retour d'appel d'outil).
"""

import asyncio
from dataclasses import dataclass, field

from pydantic_ai import Agent, RunContext
from pydantic_ai.messages import ModelRequest, UserPromptPart
from pydantic_ai.models.ollama import OllamaModel
from pydantic_ai.providers.ollama import OllamaProvider
from pydantic_ai.settings import ModelSettings

from app.config import settings
from app.rag import TicketMatch, TicketRetriever

from .prompts import QUERY_PROMPT, SYSTEM_PROMPT


@dataclass
class SupportDeps:
    retriever: TicketRetriever
    top_k: int = settings.top_k
    min_similarity: float = settings.min_similarity
    _context_cache: dict[str, str] = field(default_factory=dict)
    force_fallback: bool = False
    needs_clarification: bool = False
    clarification_message: str | None = None


model = OllamaModel(
    settings.llm_model,
    provider=OllamaProvider(base_url=settings.ollama_base_url),
)

query_agent = Agent(
    model,
    instructions=QUERY_PROMPT,
    model_settings=ModelSettings(max_tokens=40, temperature=0),
)

support_agent = Agent(
    model,
    deps_type=SupportDeps,
    instructions=SYSTEM_PROMPT,
    model_settings=ModelSettings(max_tokens=settings.max_answer_tokens, temperature=0.2),
)


def _user_turns(ctx: RunContext[SupportDeps]) -> list[str]:
    """Messages de l'utilisateur dans la conversation (historique + message courant)."""
    turns = [
        part.content
        for message in ctx.messages
        if isinstance(message, ModelRequest)
        for part in message.parts
        if isinstance(part, UserPromptPart) and isinstance(part.content, str)
    ]
    if isinstance(ctx.prompt, str) and ctx.prompt and (not turns or turns[-1] != ctx.prompt):
        turns.append(ctx.prompt)
    return turns


def _format_context(matches: list[TicketMatch]) -> str:
    if not matches:
        return "KNOWLEDGE BASE: no similar resolved incident was found."
    lines = ["KNOWLEDGE BASE (resolved incidents, most similar first):"]
    for i, m in enumerate(matches, start=1):
        solution = m.solution[: settings.max_solution_chars].rstrip()
        if len(m.solution) > settings.max_solution_chars:
            solution += "…"
        lines.append(f"{i}. Problem: {m.title or m.category}\n   Resolution: {solution}")
    return "\n".join(lines)


def build_clarification_message(matches) -> str:
    titles = [m.title for m in matches[:2]]

    services = []

    for title in titles:
        clean_title = title

        prefixes = [
            "Unable to Access the ",
            "Immediate Attention Needed: ",
            "Problem with ",
            "Trouble with ",
            "Issues with ",
            "Access Problem",
        ]

        for prefix in prefixes:
            clean_title = clean_title.replace(prefix, "")

        clean_title = clean_title.replace(" Email Access Problem", "")
        clean_title = clean_title.replace(" Email", "")

        clean_title = clean_title.strip(" -:")

        if clean_title not in services:
            services.append(clean_title)

    if len(services) >= 2:
        options = ", ".join(services[:-1]) + ", or " + services[-1]
    elif services:
        options = services[0]
    else:
        options = "the affected application or service"

    return (
        "Could you clarify which application or service "
        f"you are having trouble accessing: {options}, "
        "or another service?"
    )

async def _build_context(deps: SupportDeps, turns: list[str]) -> str:
    rewrite = await query_agent.run("\n".join(turns))

    query = (
        rewrite.output.strip().strip('"').splitlines()[0]
        if rewrite.output.strip()
        else "NONE"
    )

    print(f"\n[QUERY REWRITER] {query}")

    if query.upper().startswith("NONE"):
        return "KNOWLEDGE BASE: not needed for this message."

    print("[RETRIEVER] Recherche vectorielle + reranking")
    print("[RETRIEVER] candidate_k=20, top_k=5")

    matches = await asyncio.to_thread(
        deps.retriever.search,
        query,
        top_k=5,
        min_similarity=deps.min_similarity,
        candidate_k=20,
    )

    print(f"\n[RERANKER] {len(matches)} tickets retenus")

    for i, m in enumerate(matches, start=1):
        print(f"\n--- Ticket {i} ---")
        print(f"ID : {m.ticket_id}")
        print(f"Titre : {m.title}")
        print(f"Similarité vectorielle : {m.similarity}")
        print(f"Score reranking : {m.rerank_score}")
        print(f"Solution : {m.solution[:250]}")

    # Réinitialiser les états de contrôle
    deps.force_fallback = False
    deps.needs_clarification = False
    deps.clarification_message = None

    # 1. Vérifier si des tickets ont été trouvés
    if not matches:
        deps.force_fallback = True
        print("\n[RELEVANCE] Aucun ticket trouvé.")
        return "KNOWLEDGE BASE: no sufficiently relevant incident found."

    # 2. Vérifier le meilleur score
    best_score = matches[0].rerank_score

    if best_score is None or best_score < settings.min_rerank_score:
        deps.force_fallback = True
        print(
            f"\n[RELEVANCE] Résultats insuffisants. "
            f"Meilleur score : {best_score}"
        )
        return "KNOWLEDGE BASE: no sufficiently relevant incident found."

    # 3. Vérifier l'écart entre les deux meilleurs scores
    if len(matches) >= 2:
        second_score = matches[1].rerank_score

        if second_score is not None:
            score_gap = best_score - second_score

            print(f"\n[RELEVANCE] Meilleur score : {best_score}")
            print(f"[RELEVANCE] Deuxième meilleur score : {second_score}")
            print(f"[RELEVANCE] Écart : {score_gap:.4f}")

        
            if score_gap < 0.5:
                deps.needs_clarification = True

                deps.clarification_message = build_clarification_message(matches)

                print(
                    "\n[RELEVANCE] Résultats ambigus : "
                    "clarification nécessaire."
                )

                return (
                    "KNOWLEDGE BASE: multiple incidents have similar "
                    "relevance scores. Clarification required."
                )

    # 4. Résultats suffisamment pertinents et non ambigus
    print(
        f"\n[RELEVANCE] Résultats acceptés. "
        f"Meilleur score : {best_score}"
    )

    context = _format_context(matches)

    print("\n[CONTEXT] Contexte reranké transmis au LLM")

    return context


# async def _build_context(deps: SupportDeps, turns: list[str]) -> str:
#     rewrite = await query_agent.run("\n".join(turns))
#     query = rewrite.output.strip().strip('"').splitlines()[0] if rewrite.output.strip() else "NONE"
#     if query.upper().startswith("NONE"):
#         return "KNOWLEDGE BASE: not needed for this message."
#     matches = await asyncio.to_thread(
#         deps.retriever.search, query, top_k=deps.top_k, min_similarity=deps.min_similarity
#     )
#     return _format_context(matches)


@support_agent.instructions
async def knowledge_base(ctx: RunContext[SupportDeps]) -> str:
    """Ajoute aux instructions les incidents résolus les plus proches de la demande."""
    turns = _user_turns(ctx)[-5:]
    if not turns:
        return ""
    key = "\n".join(turns)
    if key not in ctx.deps._context_cache:
        ctx.deps._context_cache[key] = await _build_context(ctx.deps, turns)
    return ctx.deps._context_cache[key]


@support_agent.output_validator
def validate_support_response(ctx: RunContext[SupportDeps], output: str) -> str:
    print("\n[OUTPUT VALIDATOR]")
    print(f"partial_output = {ctx.partial_output}")
    print(f"output reçu = {output!r}")
    print(f"force_fallback = {ctx.deps.force_fallback}")
    print(f"needs_clarification = {ctx.deps.needs_clarification}")

    if ctx.partial_output:
        return output

    if ctx.deps.force_fallback:
        print("[OUTPUT] Réponse de secours appliquée.")
        return "Further investigation is required."

    if ctx.deps.needs_clarification:
        message = (
            ctx.deps.clarification_message
            or "Could you clarify which application or service is affected?"
        )
        print(f"[OUTPUT] Réponse finale déterministe : {message}")
        return message

    return output