"""
API de la file de validation du LLM Scraper.
Expose pending_validations.json pour l'app mobile :
  GET  /api/v1/validations                → produits EN_ATTENTE (plus récents d'abord)
  POST /api/v1/validations/{id}/approve   → POST du ready_payload vers Spring Boot puis statut VALIDEE
  POST /api/v1/validations/{id}/ignore    → statut IGNOREE
L'id d'une entrée est son timestamp (unique dans le journal).
"""

import threading
from datetime import datetime, timedelta

import requests
from fastapi import APIRouter, HTTPException

from llm_scraper import pending_store
from llm_scraper.erp_connector import SPRING_CONFIG

router = APIRouter()

# Sérialise la séquence « vérifier statut → POST Spring Boot → marquer VALIDEE » :
# deux clics simultanés sur Approuver créeraient sinon le produit en double
# dans MongoDB.
_approve_lock = threading.Lock()

# L'interface n'affiche que les produits les plus importants
MAX_ITEMS = 10

# Fenêtre d'affichage : seuls les produits scrapés durant les 7 derniers
# jours sont montrés. Filtre de LECTURE uniquement — le journal
# pending_validations.json n'est jamais modifié ni purgé.
DISPLAY_WINDOW_DAYS = 7


def _within_display_window(entry: dict) -> bool:
    try:
        ts = datetime.fromisoformat(entry.get("timestamp", ""))
    except (TypeError, ValueError):
        return True  # date illisible → affiché par prudence
    return datetime.now() - ts <= timedelta(days=DISPLAY_WINDOW_DAYS)


def _to_api_item(entry: dict) -> dict:
    payload = entry.get("ready_payload") or {}
    meta = payload.get("_scraper_meta") or {}
    image = entry.get("image") or meta.get("image_url")
    price = entry.get("price")
    has_price = (payload.get("unitPrice") or 0) > 0

    # Les entrées créées avant le ranker hybride n'ont pas suggested_action :
    # on applique la même règle de décision a posteriori.
    action = entry.get("suggested_action")
    if action not in ("RECOMMANDE", "A_EXAMINER"):
        action = "RECOMMANDE" if (entry.get("score") or 0) >= 70 and has_price else "A_EXAMINER"
    return {
        "id"            : entry.get("timestamp"),
        "name"          : entry.get("product_name"),
        "score"         : entry.get("score"),
        "source"        : entry.get("source"),
        "url"           : entry.get("url"),
        "recommendation": entry.get("recommendation"),
        "triggeredBy"   : entry.get("triggered_by"),
        "date"          : entry.get("timestamp"),
        "status"        : entry.get("status"),
        "scoreBreakdown": entry.get("score_breakdown"),
        "recommended"   : action == "RECOMMANDE",
        "hasPrice"      : has_price,
        "price"         : price if price and price != "N/A" else None,
        "hasImage"      : bool(image and image != "N/A"),
        "image"         : image if image and image != "N/A" else None,
    }


@router.get("/validations")
def list_pending_validations():
    entries = [
        e for e in pending_store.read_entries()
        if e.get("status") == "EN_ATTENTE" and _within_display_window(e)
    ]
    # Tri par SCORE seul (pas de bonus) + top 10.
    items = [_to_api_item(e) for e in entries]
    items.sort(key=lambda i: (i["score"] or 0, i["date"] or ""), reverse=True)
    return items[:MAX_ITEMS]


@router.post("/validations/{entry_id}/approve")
def approve_validation(entry_id: str):
    with _approve_lock:
        entry = next(
            (e for e in pending_store.read_entries() if e.get("timestamp") == entry_id),
            None,
        )
        if entry is None:
            raise HTTPException(status_code=404, detail="Entrée introuvable")
        if entry.get("status") != "EN_ATTENTE":
            raise HTTPException(status_code=409, detail=f"Entrée déjà traitée ({entry.get('status')})")

        payload = {k: v for k, v in (entry.get("ready_payload") or {}).items() if k != "_scraper_meta"}
        if not payload.get("name"):
            raise HTTPException(status_code=422, detail="ready_payload invalide")

        url = SPRING_CONFIG["base_url"] + SPRING_CONFIG["products_endpoint"]
        try:
            resp = requests.post(url, json=payload, timeout=SPRING_CONFIG["timeout"])
            resp.raise_for_status()
            created = resp.json()
        except requests.exceptions.RequestException as e:
            raise HTTPException(status_code=502, detail=f"Spring Boot injoignable : {e}")

        pending_store.update_status(entry_id, "VALIDEE")
    return {"status": "VALIDEE", "springId": created.get("id"), "item": _to_api_item(entry)}


@router.post("/validations/{entry_id}/ignore")
def ignore_validation(entry_id: str):
    updated = pending_store.update_status(entry_id, "IGNOREE")
    if updated is None:
        raise HTTPException(status_code=404, detail="Entrée introuvable")
    return {"status": "IGNOREE", "item": _to_api_item(updated)}
