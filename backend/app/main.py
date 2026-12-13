"""Serveur FastAPI exposant l'agent via le protocole AG-UI.

Lancement (depuis backend/) :
    uvicorn app.main:app --reload --port 8000
"""

import asyncio
import time
from contextlib import asynccontextmanager, suppress

import httpx
from fastapi import FastAPI
from starlette.requests import Request
from starlette.responses import Response
from pydantic_ai.ui.ag_ui import AGUIAdapter
from uuid import uuid4

from ag_ui.core import (
    RunFinishedEvent,
    TextMessageStartEvent,
    TextMessageContentEvent,
    TextMessageEndEvent,
)

from app.agent import SupportDeps, support_agent
from app.config import settings
from app.rag import get_retriever
from app.storage import router as storage_router

# API native d'Ollama (l'API compatible OpenAI ne permet pas de régler keep_alive)
OLLAMA_NATIVE_URL = settings.ollama_base_url.removesuffix("/").removesuffix("/v1")
KEEP_WARM_EVERY_S = 240



class SupportAGUIAdapter(AGUIAdapter):
    """Adaptateur AG-UI qui remplace les réponses non pertinentes ou ambiguës."""

    support_deps: SupportDeps | None = None

    async def transform_stream(
        self,
        stream,
        on_complete=None,
        on_cancel=None,
    ):
        replacement_sent = False

        async for event in super().transform_stream(
            stream,
            on_complete=on_complete,
            on_cancel=on_cancel,
        ):
            deps = self.support_deps

            replace_response = (
                deps is not None
                and (deps.needs_clarification or deps.force_fallback)
            )

            # Bloquer les fragments de texte générés par le LLM.
            if replace_response and isinstance(
                event,
                (
                    TextMessageStartEvent,
                    TextMessageContentEvent,
                    TextMessageEndEvent,
                ),
            ):
                continue

            # Envoyer la réponse déterministe avant RUN_FINISHED.
            if (
                replace_response
                and isinstance(event, RunFinishedEvent)
                and not replacement_sent
            ):
                if deps.needs_clarification:
                    message = (
                        deps.clarification_message
                        or "Could you clarify which application or service is affected?"
                    )
                else:
                    message = "Further investigation is required."

                message_id = str(uuid4())

                yield TextMessageStartEvent(
                    messageId=message_id,
                    role="assistant",
                )
                yield TextMessageContentEvent(
                    messageId=message_id,
                    delta=message,
                )
                yield TextMessageEndEvent(
                    messageId=message_id,
                )

                replacement_sent = True

            yield event



def create_support_deps() -> SupportDeps:
    return SupportDeps(retriever=get_retriever())


async def keep_model_warm() -> None:
    """Charge le modèle dans Ollama et l'y maintient : évite ~5-10 s de rechargement
    au premier message après une période d'inactivité."""
    async with httpx.AsyncClient(timeout=120) as client:
        while True:
            with suppress(httpx.HTTPError):
                await client.post(
                    f"{OLLAMA_NATIVE_URL}/api/generate",
                    json={"model": settings.llm_model, "keep_alive": settings.ollama_keep_alive},
                )
            await asyncio.sleep(KEEP_WARM_EVERY_S)


async def warm_up_pipeline() -> None:
    """Exécute une demande fictive au démarrage : le premier vrai message ne paie plus
    le coût de mise en route (chargement du modèle, premier calcul du prompt)."""
    try:
        t = time.perf_counter()
        await support_agent.run(
            "I cannot connect to the VPN.",
            deps=create_support_deps(),
        )
        print(f"[startup] Pipeline préchauffé en {time.perf_counter() - t:.0f}s", flush=True)
    except Exception as exc:  # le serveur doit démarrer même si Ollama est indisponible
        print(f"[startup] Préchauffage impossible : {exc!r}", flush=True)


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Préchargement du modèle d'embeddings et de ChromaDB (évite la latence au 1er message)
    retriever = get_retriever()
    print(f"[startup] ChromaDB '{settings.chroma_collection}' : {retriever.count()} tickets", flush=True)
    print(f"[startup] LLM : {settings.llm_model} via {settings.ollama_base_url}", flush=True)
    tasks = [asyncio.create_task(keep_model_warm()), asyncio.create_task(warm_up_pipeline())]
    yield
    for task in tasks:
        task.cancel()


app = FastAPI(title="IT Support Agent", lifespan=lifespan)

app.include_router(storage_router)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "tickets": get_retriever().count(), "llm": settings.llm_model}



@app.post("/")
async def run_agent(request: Request) -> Response:
    """Endpoint AG-UI personnalisé pour CopilotKit."""
    deps = create_support_deps()

    adapter = await SupportAGUIAdapter.from_request(
        request,
        agent=support_agent,
    )

    # Transmettre les mêmes dépendances au flux AG-UI.
    adapter.support_deps = deps

    events = adapter.run_stream(deps=deps)

    return adapter.streaming_response(events)

