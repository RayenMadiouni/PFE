"""
Extraction IA d'une fiche produit à partir d'une photo (formulaire d'ajout admin).
  POST /api/v1/products/extract-from-image
    body : { "image_base64": "<jpeg en base64>", "mime_type": "image/jpeg" }
    →      { "isProduct": bool, "fields": {name, categoryEnc, seasonEnc, unitPrice},
             "missing": [champs restés à null] }

Règle stricte transmise au modèle : un champ non déductible de la photo est
renvoyé à null — jamais inventé. C'est l'admin qui complète ensuite le
formulaire ; seuls les champs visibles sur une photo sont extraits, les
données métier (stock, ventes, marge…) restent toujours à sa charge.
"""

import os
import re

from fastapi import APIRouter, HTTPException
from groq import Groq
from pydantic import BaseModel

from llm_scraper.groq_utils import _extract_json, chat_completion_with_retry

router = APIRouter()

client = Groq(api_key=os.environ.get("GROQ_API_KEY"))

# Seul modèle multimodal (vision) disponible sur ce compte Groq — vérifié via
# client.models.list() : les Llama vision n'y figurent plus. Qwen 3.6 est un
# modèle de raisonnement : reasoning_format="hidden" masque ses blocs <think>.
VISION_MODEL = "qwen/qwen3.6-27b"

# Mêmes valeurs que le formulaire mobile (CAT_COLORS / SEASONS)
CATEGORIES = ["Épicerie", "Artisanat", "Cosmétique", "Textile", "Boissons"]
SEASONS = ["summer", "winter", "spring", "fall"]
EXTRACTABLE_FIELDS = ["name", "categoryEnc", "seasonEnc", "unitPrice"]

# Groq refuse les images base64 au-delà de 4 Mo — le mobile redimensionne
# à 1024 px avant l'envoi, cette limite n'est qu'un garde-fou.
MAX_BASE64_CHARS = 4_500_000

PROMPT = f"""Tu analyses la photo d'un produit destiné au catalogue d'une boutique
e-commerce tunisienne (micro-entrepreneurs : épicerie, artisanat, cosmétique,
textile, boissons).

Réponds UNIQUEMENT avec un objet JSON ayant exactement ces clés :
- "isProduct"   : true si la photo montre bien un produit commercialisable, sinon false
- "name"        : nom commercial précis du produit en français, avec contenance/format
                  si lisible (ex. "Huile d'olive Chemlali 1L") — null si indéterminable
- "categoryEnc" : une valeur parmi {CATEGORIES} — null si aucune ne convient clairement
- "seasonEnc"   : saison de consommation typique parmi {SEASONS}
                  — null si le produit n'est pas saisonnier ou en cas de doute
- "unitPrice"   : prix de vente en dinars tunisiens (nombre), UNIQUEMENT s'il est
                  lisible sur la photo (étiquette, affichette) — sinon null

RÈGLE ABSOLUE : n'invente jamais une valeur. En cas de doute sur un champ,
mets null : un humain complétera le formulaire. Si isProduct est false,
mets tous les autres champs à null."""


class ImageIn(BaseModel):
    image_base64: str
    mime_type: str = "image/jpeg"


def _ask_vision_model(payload: ImageIn) -> dict:
    messages = [{
        "role": "user",
        "content": [
            {"type": "text", "text": PROMPT},
            {"type": "image_url", "image_url": {
                "url": f"data:{payload.mime_type};base64,{payload.image_base64}",
            }},
        ],
    }]
    try:
        response = chat_completion_with_retry(
            client,
            model=VISION_MODEL,
            messages=messages,
            temperature=0.1,
            max_tokens=2500,
            response_format={"type": "json_object"},
            reasoning_format="hidden",
        )
    except Exception:
        # Certaines combinaisons (json_object / reasoning_format + image)
        # peuvent être refusées selon le modèle : on retente en parsing libre.
        response = chat_completion_with_retry(
            client,
            model=VISION_MODEL,
            messages=messages,
            temperature=0.1,
            max_tokens=2500,
        )
    content = response.choices[0].message.content or ""
    # Repli si le raisonnement arrive quand même dans le contenu
    content = re.sub(r"<think>.*?</think>", "", content, flags=re.DOTALL)
    return _extract_json(content)


def _clean_fields(raw: dict) -> dict:
    """Ne garde que des valeurs sûres — tout le reste retombe à null."""
    name = raw.get("name")
    name = name.strip() if isinstance(name, str) and name.strip() else None

    category = raw.get("categoryEnc")
    if category not in CATEGORIES:
        category = None

    season = raw.get("seasonEnc")
    if season not in SEASONS:
        season = None

    price = raw.get("unitPrice")
    try:
        price = round(float(price), 3) if price is not None else None
        if price is not None and price <= 0:
            price = None
    except (TypeError, ValueError):
        price = None

    return {"name": name, "categoryEnc": category, "seasonEnc": season, "unitPrice": price}


@router.post("/products/extract-from-image")
def extract_product_from_image(payload: ImageIn):
    if not payload.image_base64:
        raise HTTPException(status_code=422, detail="Image vide")
    if len(payload.image_base64) > MAX_BASE64_CHARS:
        raise HTTPException(status_code=413, detail="Image trop lourde (max ~3 Mo)")

    try:
        raw = _ask_vision_model(payload)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Analyse IA indisponible : {e}")

    is_product = bool(raw.get("isProduct"))
    fields = _clean_fields(raw) if is_product else {f: None for f in EXTRACTABLE_FIELDS}
    missing = [f for f in EXTRACTABLE_FIELDS if fields[f] is None]
    return {"isProduct": is_product, "fields": fields, "missing": missing}
