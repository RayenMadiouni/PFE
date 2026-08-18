"""
Étape 3 : LLM Parser (Groq - gratuit)
Prend les produits bruts scrapés et utilise llama-3.3
pour les nettoyer, structurer et filtrer.
"""

import json
import os
from groq import Groq

from llm_scraper.groq_utils import groq_json

client = Groq(api_key=os.environ.get("GROQ_API_KEY"))

# Modèle léger : le nettoyage/structuration n'a pas besoin du 70b, et
# llama-3.1-8b-instant dispose d'un quota journalier séparé bien plus grand.
PARSER_MODEL = "llama-3.1-8b-instant"

# Nombre max de produits bruts par appel LLM. Le tier gratuit Groq limite
# chaque requête à ~6000 tokens : 30+ produits dans un seul prompt → 413
# "Request too large" (non retryable) et tout le job plantait.
MAX_PRODUCTS_PER_CALL = 8


def _compact(p: dict, idx: int) -> dict:
    """Tronque les champs des produits bruts pour économiser les tokens."""
    compact = {
        "id"     : idx,
        "name"   : str(p.get("name", ""))[:120],
        "price"  : str(p.get("price", ""))[:40],
        "url"    : str(p.get("url", ""))[:200],
        "snippet": str(p.get("snippet", ""))[:200],
    }
    # Champs issus de l'enrichissement de page (page_enricher)
    if p.get("price_value"):
        compact["price_value"] = p["price_value"]
        compact["currency"] = str(p.get("currency", ""))[:8]
    image = p.get("image", "N/A")
    if image and image != "N/A":
        compact["image"] = str(image)[:200]
    return compact


def _parse_chunk(
    raw_products: list[dict],
    source: str,
    original_product: dict,
    criteria: dict
) -> tuple[list[dict], int]:
    """Envoie UN lot de produits bruts (≤ MAX_PRODUCTS_PER_CALL) au LLM."""

    prompt = f"""Tu es un expert en analyse de produits e-commerce.

Produit original en forte croissance :
- Nom      : {original_product['product_name']}
- Catégorie: {original_product.get('category', 'N/A')}
- Marque   : {original_product.get('brand', 'N/A')}

Critères pour un produit similaire :
- Obligatoires : {criteria.get('must_have', [])}
- Optionnels   : {criteria.get('nice_to_have', [])}

Produits bruts scrapés depuis {source} :
{json.dumps([_compact(p, i) for i, p in enumerate(raw_products)], ensure_ascii=False)}

Retourne UNIQUEMENT un OBJET JSON valide avec cette structure exacte :
{{
  "products": [
    {{
      "id"                : 0,
      "name"              : "nom nettoyé et normalisé",
      "price"             : "prix normalisé (ex: 2.500 DT ou $3.99)",
      "price_value"       : 0.0,
      "currency"          : "DT ou USD ou EUR",
      "url"               : "url du produit",
      "image"             : "url image",
      "source"            : "{source}",
      "is_similar"        : true,
      "similarity_reason" : "pourquoi ce produit est similaire",
      "missing_info"      : ["liste des infos manquantes"]
    }}
  ]
}}

Règles :
- "id" = recopie EXACTEMENT l'id du produit brut correspondant (obligatoire)
- Un élément par produit brut, c'est un VRAI PRODUIT achetable (pas un article de presse, un guide d'achat ou une page de résultats de recherche)
- Si nom est N/A → déduis depuis l'URL
- Si prix est N/A → price_value = 0.0
- is_similar = true SEULEMENT si le produit respecte les critères obligatoires ET est un produit récent encore commercialisé"""

    data = groq_json(client, model=PARSER_MODEL, prompt=prompt, max_tokens=2000, temperature=0.1)

    parsed = data.get("products", []) if isinstance(data, dict) else data
    if not isinstance(parsed, list):
        parsed = []
    similar = [p for p in parsed if isinstance(p, dict) and p.get("is_similar", False)]

    # Le prix/l'image trouvés par l'enrichisseur de page font AUTORITÉ :
    # on les réinjecte pour que le LLM ne puisse ni les perdre ni les altérer.
    # Appariement par id (position dans raw_products) — insensible aux URLs
    # altérées par le LLM ; repli sur l'URL pour les réponses sans id.
    raw_by_url = {p.get("url"): p for p in raw_products if p.get("url")}
    for item in similar:
        raw = None
        idx = item.get("id")
        if isinstance(idx, int) and 0 <= idx < len(raw_products):
            raw = raw_products[idx]
        if raw is None:
            raw = raw_by_url.get(item.get("url"))
        item.pop("id", None)
        if not raw:
            continue
        # L'URL réelle du produit brut fait autorité elle aussi
        if raw.get("url"):
            item["url"] = raw["url"]
        if (raw.get("price_value") or 0) > 0:
            item["price_value"] = raw["price_value"]
            item["currency"] = raw.get("currency") or item.get("currency")
            item["price"] = raw.get("price") or item.get("price")
        raw_image = raw.get("image")
        if raw_image and raw_image != "N/A" and item.get("image") in (None, "", "N/A"):
            item["image"] = raw_image

    return similar, len(parsed)


def parse_products_with_llm(
    raw_products: list[dict],
    source: str,
    original_product: dict,
    criteria: dict
) -> list[dict]:
    """
    Envoie les produits bruts au LLM pour nettoyage et structuration,
    par lots de MAX_PRODUCTS_PER_CALL pour rester sous la limite de
    tokens par requête du tier gratuit Groq.
    """

    if not raw_products:
        print(f"  ⚠️  {source} — aucun produit brut à parser")
        return []

    n_chunks = (len(raw_products) + MAX_PRODUCTS_PER_CALL - 1) // MAX_PRODUCTS_PER_CALL
    print(f"  🧠 LLM parsing {source} — {len(raw_products)} produits "
          f"({n_chunks} lot(s))...")

    similar: list[dict] = []
    total_parsed = 0
    for start in range(0, len(raw_products), MAX_PRODUCTS_PER_CALL):
        chunk = raw_products[start:start + MAX_PRODUCTS_PER_CALL]
        chunk_similar, chunk_parsed = _parse_chunk(chunk, source, original_product, criteria)
        similar.extend(chunk_similar)
        total_parsed += chunk_parsed

    print(f"  ✅ {source} — {len(similar)}/{total_parsed} produits similaires retenus")
    return similar


def parse_all_results(
    raw_results: dict,
    original_product: dict,
    generated_queries: dict
) -> list[dict]:
    """
    Parse les résultats bruts de tous les sites.
    """

    print("\n🧠 Démarrage du LLM Parser...\n")

    criteria   = generated_queries.get("similar_product_criteria", {})
    all_parsed = []

    for site, products in raw_results.items():
        if not products:
            continue
        parsed = parse_products_with_llm(
            raw_products=products,
            source=site,
            original_product=original_product,
            criteria=criteria
        )
        all_parsed.extend(parsed)

    # Dédoublonnage par nom
    seen_names     = set()
    unique_products = []
    for p in all_parsed:
        name_key = str(p.get("name", "")).lower()[:30]
        if not name_key:
            continue
        if name_key not in seen_names:
            seen_names.add(name_key)
            unique_products.append(p)

    print(f"\n📋 LLM Parser terminé — {len(unique_products)} produits uniques et similaires\n")
    return unique_products


# ─── Test ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":

    mock_raw_results = {
        "tayara": [
            {"source": "tayara.tn", "name": "Pepsi  1 litre  bouteille plastique",
             "price": "2 500", "url": "https://www.tayara.tn/item/pepsi-1l",
             "image": "https://img.tayara.tn/pepsi.jpg"},
            {"source": "tayara.tn", "name": "N/A", "price": "N/A",
             "url": "https://www.tayara.tn/item/fanta-orange-1l", "image": "N/A"},
            {"source": "tayara.tn", "name": "Voiture occasion Toyota 2019",
             "price": "45 000 DT", "url": "https://www.tayara.tn/item/toyota", "image": "N/A"}
        ],
        "amazon": [
            {"source": "amazon.com", "name": "Pepsi Cola, 1 Liter Bottle",
             "price": "$1.99", "url": "https://amazon.com/pepsi-1l",
             "image": "https://m.media-amazon.com/pepsi.jpg", "rating": "4.6 out of 5 stars"},
            {"source": "amazon.com", "name": "Sprite Lemon-Lime Soda 1L",
             "price": "$2 09", "url": "https://amazon.com/sprite-1l",
             "image": "https://m.media-amazon.com/sprite.jpg", "rating": "4.4 out of 5 stars"}
        ],
    }

    mock_original = {
        "product_name": "Coca Cola 1L",
        "category"    : "Boissons",
        "brand"       : "Coca-Cola",
        "signal"      : "HIGH_SALES_GROWTH"
    }

    mock_generated_queries = {
        "similar_product_criteria": {
            "must_have"             : ["boisson gazeuse", "format >= 500ml"],
            "nice_to_have"          : ["version light/zero", "grande marque"],
            "price_range_multiplier": 0.8
        }
    }

    parsed_products = parse_all_results(
        raw_results=mock_raw_results,
        original_product=mock_original,
        generated_queries=mock_generated_queries
    )

    print("✅ Résultat final du LLM Parser :")
    print(json.dumps(parsed_products, indent=2, ensure_ascii=False))
