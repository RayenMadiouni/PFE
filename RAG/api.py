"""
API FastAPI du chatbot RAG — à consommer depuis l'app mobile React Native.

Endpoints :
  POST   /api/v1/chat                      {message, session_id?, pipeline?} -> {session_id, reponse}
  GET    /api/v1/chat/{session_id}/historique
  DELETE /api/v1/chat/{session_id}        (réinitialise la conversation)
  GET    /health

Sessions : le mobile n'envoie que son session_id ; l'état de conversation
(SessionMemoire : historique, produit en discussion, produits proposés) vit
côté serveur, avec un verrou par session (deux messages simultanés du même
client ne peuvent pas corrompre l'historique) et une purge après 1 h
d'inactivité. NOTE production : ce registre est en mémoire du processus —
pour plusieurs workers/instances, le déplacer vers Redis ou une base.

Lancement (depuis le dossier RAG, pour que .env soit trouvé) :
    py -m uvicorn api:app --host 0.0.0.0 --port 8000
"""

import threading
import time
import uuid
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

import agent
import orchestrator

app = FastAPI(
    title="Chatbot RAG E-commerce",
    description="Assistant vendeur (agent à outils + recherche hybride + FAQ)",
    version="1.0",
)

# React Native n'impose pas de CORS en natif, mais le mode debug (Expo web)
# et les tests navigateur oui — ouvert en dev, à restreindre en production.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

DUREE_VIE_SESSION_S = 3600

_sessions = {}          # session_id -> {"session", "verrou", "vu"}
_verrou_registre = threading.Lock()


class RequeteChat(BaseModel):
    message: str
    session_id: Optional[str] = None      # absent au 1er message -> créé par le serveur
    pipeline: str = "agent"               # "agent" (défaut) ou "routeur" (ancien pipeline)


class ReponseChat(BaseModel):
    session_id: str
    reponse: str
    # DEBUG : modèle LLM ayant rédigé cette réponse — "qwen/..." (principal),
    # "llama-..." (secours après bascule 429), "code (sans LLM)" (réponse
    # déterministe) ou "aucun (échec des modèles)" (erreur technique).
    modele: Optional[str] = None


def _obtenir_session(session_id):
    """Retourne (session_id, entrée) — crée la session si besoin, purge les
    sessions inactives. Un session_id inconnu (ex: serveur redémarré) repart
    proprement sur une conversation vide au lieu d'une erreur."""
    with _verrou_registre:
        maintenant = time.time()
        for sid in [s for s, v in _sessions.items() if maintenant - v["vu"] > DUREE_VIE_SESSION_S]:
            del _sessions[sid]

        if not session_id:
            session_id = uuid.uuid4().hex
        entree = _sessions.get(session_id)
        if entree is None:
            entree = _sessions[session_id] = {
                "session": orchestrator.SessionMemoire(),
                "verrou": threading.Lock(),
                "vu": maintenant,
            }
        entree["vu"] = maintenant
        return session_id, entree


@app.post("/api/v1/chat", response_model=ReponseChat)
def chat(req: RequeteChat):
    message = (req.message or "").strip()
    if not message:
        raise HTTPException(status_code=400, detail="Le message est vide.")
    if req.pipeline not in ("agent", "routeur"):
        raise HTTPException(status_code=400, detail="pipeline doit être 'agent' ou 'routeur'.")

    session_id, entree = _obtenir_session(req.session_id)
    repondre = orchestrator.repondre if req.pipeline == "routeur" else agent.repondre

    with entree["verrou"]:
        try:
            reponse = repondre(message, entree["session"])
        except Exception as e:
            raise HTTPException(status_code=502, detail=f"Échec du chatbot : {e}")

    modele = getattr(entree["session"], "modele_derniere_reponse", None)
    print(f"[api] session={session_id[:8]} pipeline={req.pipeline} modèle={modele}")
    return ReponseChat(session_id=session_id, reponse=reponse, modele=modele)


@app.get("/api/v1/chat/{session_id}/historique")
def historique(session_id: str):
    entree = _sessions.get(session_id)
    if entree is None:
        raise HTTPException(status_code=404, detail="Session inconnue ou expirée.")
    return {
        "session_id": session_id,
        "echanges": [
            {"client": q, "assistant": r} for q, r in entree["session"].echanges
        ],
    }


@app.delete("/api/v1/chat/{session_id}")
def reinitialiser(session_id: str):
    with _verrou_registre:
        _sessions.pop(session_id, None)
    return {"session_id": session_id, "statut": "réinitialisée"}


@app.get("/health")
def health():
    return {"statut": "ok", "sessions_actives": len(_sessions)}
