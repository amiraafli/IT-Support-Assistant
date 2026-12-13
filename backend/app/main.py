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

from app.agent import SupportDeps, support_agent
from app.config import settings
from app.rag import get_retriever
from app.storage import router as storage_router

# API native d'Ollama (l'API compatible OpenAI ne permet pas de régler keep_alive)
OLLAMA_NATIVE_URL = settings.ollama_base_url.removesuffix("/").removesuffix("/v1")
KEEP_WARM_EVERY_S = 240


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
            "Je n'arrive pas à me connecter au VPN.",
            deps=SupportDeps(retriever=get_retriever()),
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
    """Endpoint AG-UI : c'est cette URL que CopilotKit appelle (HttpAgent)."""
    deps = SupportDeps(retriever=get_retriever())
    return await AGUIAdapter.dispatch_request(request, agent=support_agent, deps=deps)
