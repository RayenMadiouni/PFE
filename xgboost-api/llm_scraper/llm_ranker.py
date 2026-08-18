"""
Étape 4 : Ranker hybride (LLM + règles déterministes)

Le LLM ne juge QUE la similarité (0-40) — la seule chose qu'il évalue
bien. Le reste du score est calculé en Python, de façon déterministe
et reproductible :
  - Similarité (LLM)          : 0-40
  - Complétude des données    : 0-30  (prix +15, image +10, nom propre +5)
  - Fiabilité de la source    : 0-20  (marchand tunisien 20, international 15,
                                       autre marchand 10, presse/blog 0)
  - Cohérence du prix         : 0-10  (dans la fourchette ×0,3–×3 du produit
                                       déclencheur)

Décision (remplace l'ancien seuil 85) — AUCUN ajout automatique :
  score >= 70 ET prix connu → RECOMMANDE  (file de validation, badge « Recommandé »)
  score >= 40               → A_EXAMINER  (file de validation)
  score < 40                → IGNORER
Le SEUL chemin vers MongoDB est la validation manuelle dans l'interface.
"""

import json
import os

from groq import Groq

from llm_scraper.erp_connector import _price_in_tnd
from llm_scraper.groq_utils import groq_json

client = Groq(api_key=os.environ.get("GROQ_API_KEY"))

# Seuils de décision
RECOMMEND_MIN = 70  # « Recommandé » dans la file (si prix connu)
WATCH_MIN     = 40  # en dessous → ignoré

# Sources marchandes reconnues
TRUSTED_TN_DOMAINS = (
    "jumia.com.tn", "tayara.tn", "mytek.tn", "spacenet.tn",
    "tunisianet.com.tn", "samsungtunisie.tn", "samsungshop.tn",
)
INTL_MARKET_DOMAINS = (
    "amazon.", "ebay.", "cdiscount.", "fnac.", "darty.", "aliexpress.",
)

# Mots typiques d'un titre d'article/guide (pas un nom de produit)
BAD_NAME_WORDS = (
    "meilleur", "top 10", "top10", "guide", "comparatif", "classement",
    "actualité", "avis", "test du", "?", "s?k=",
)


# ─── Composantes déterministes du score ──────────────────────────────────────

def _score_completeness(p: dict) -> int:
    """0-30 : prix extrait +15, image +10, nom de produit propre +5."""
    pts = 0
    if (p.get("price_value") or 0) > 0:
        pts += 15
    image = p.get("image")
    if image and image != "N/A":
        pts += 10
    name = str(p.get("name") or "").strip()
    if name and len(name) <= 80 and not any(w in name.lower() for w in BAD_NAME_WORDS):
        pts += 5
    return pts


def _score_source(p: dict) -> int:
    """0-20 selon la fiabilité de la source."""
    url = str(p.get("url") or "").lower()
    if any(d in url for d in TRUSTED_TN_DOMAINS):
        return 20
    if any(d in url for d in INTL_MARKET_DOMAINS):
        return 15
    if (p.get("price_value") or 0) > 0:
        return 10  # page qui expose un prix structuré = site marchand
    return 0


def _score_price_coherence(p: dict, original_product: dict) -> int:
    """0-10 : le prix (converti en TND) est-il plausible vs le déclencheur ?"""
    try:
        orig = float(original_product.get("unit_price") or 0)
    except (TypeError, ValueError):
        orig = 0.0
    price_tnd = _price_in_tnd(p)
    if orig > 0 and price_tnd > 0 and 0.3 * orig <= price_tnd <= 3 * orig:
        return 10
    return 0


def _decide(score: int, has_price: bool) -> str:
    if score >= RECOMMEND_MIN and has_price:
        return "RECOMMANDE"
    if score >= WATCH_MIN:
        return "A_EXAMINER"
    return "IGNORER"


# ─── Similarité (seule partie confiée au LLM) ────────────────────────────────

def _llm_similarity(parsed_products: list[dict], original_product: dict) -> dict:
    """Retourne {index: (similarité 0-40, raison)} pour chaque produit."""
    items = [
        {
            "id": i,
            "name": str(p.get("name") or "")[:100],
            "price": str(p.get("price") or "N/A")[:30],
            "source": p.get("source"),
        }
        for i, p in enumerate(parsed_products)
    ]

    prompt = f"""Tu es un expert e-commerce. Produit de référence en forte croissance :
- Nom       : {original_product['product_name']}
- Catégorie : {original_product.get('category', 'N/A')}

Produits candidats :
{json.dumps(items, ensure_ascii=False)}

Pour CHAQUE candidat, note sa similarité avec le produit de référence de 0 à 40 :
- 30-40 : équivalent direct ou concurrent immédiat (même type de produit, même gamme)
- 15-29 : même catégorie mais gamme ou usage différent
- 1-14  : lien faible avec le produit de référence
- 0     : sans rapport, obsolète, ou n'est pas un vrai produit achetable

Retourne UNIQUEMENT un OBJET JSON avec cette structure exacte :
{{"items": [{{"id": 0, "similarity": 35, "reason": "phrase courte expliquant la note"}}]}}"""

    data = groq_json(
        client,
        model="llama-3.3-70b-versatile",
        prompt=prompt,
        max_tokens=1500,
        temperature=0.2,
    )

    out = {}
    raw_items = data.get("items", []) if isinstance(data, dict) else []
    for it in raw_items if isinstance(raw_items, list) else []:
        if isinstance(it, dict) and isinstance(it.get("id"), int):
            try:
                sim = max(0, min(40, int(it.get("similarity") or 0)))
            except (TypeError, ValueError):
                sim = 0
            out[it["id"]] = (sim, str(it.get("reason") or ""))
    return out


# ─── Ranking principal ───────────────────────────────────────────────────────

def rank_products_with_llm(
    parsed_products: list[dict],
    original_product: dict,
    top_n: int = 5
) -> list[dict]:
    """Score hybride : similarité LLM + composantes déterministes."""

    if not parsed_products:
        print("  ⚠️  Aucun produit à scorer")
        return []

    print(f"  🏆 Ranker hybride — scoring de {len(parsed_products)} produits...")

    similarities = _llm_similarity(parsed_products, original_product)

    ranked = []
    for i, p in enumerate(parsed_products):
        sim, reason = similarities.get(i, (0, "non évalué par le LLM"))
        completeness = _score_completeness(p)
        source_pts = _score_source(p)
        coherence = _score_price_coherence(p, original_product)
        score = sim + completeness + source_pts + coherence
        # Prix fiable = convertible en TND (devise connue) — un prix en
        # devise inconnue ne peut pas ouvrir le badge RECOMMANDE.
        has_price = _price_in_tnd(p) > 0

        ranked.append({
            **p,
            "score": score,
            "score_breakdown": {
                "similarite"     : sim,
                "completude"     : completeness,
                "source"         : source_pts,
                "coherence_prix" : coherence,
            },
            "recommendation": reason,
            "suggested_action": _decide(score, has_price),
        })

    ranked.sort(key=lambda x: x.get("score", 0), reverse=True)
    for i, p in enumerate(ranked, start=1):
        p["rank"] = i
    if top_n:
        ranked = ranked[:top_n]

    to_rec   = [p for p in ranked if p.get("suggested_action") == "RECOMMANDE"]
    to_watch = [p for p in ranked if p.get("suggested_action") == "A_EXAMINER"]
    to_ignore= [p for p in ranked if p.get("suggested_action") == "IGNORER"]

    print(f"  ✅ Ranking terminé :")
    print(f"     🟢 RECOMMANDE  : {len(to_rec)} produits")
    print(f"     🟡 A_EXAMINER  : {len(to_watch)} produits")
    print(f"     🔴 IGNORER     : {len(to_ignore)} produits")

    return ranked


def generate_recommendation_report(ranked_products: list[dict], original_product: dict) -> str:
    """Génère un rapport texte lisible pour le manager ERP."""

    to_add  = [p for p in ranked_products if p.get("suggested_action") == "RECOMMANDE"]
    to_watch= [p for p in ranked_products if p.get("suggested_action") == "A_EXAMINER"]

    report = []
    report.append("=" * 60)
    report.append("📊 RAPPORT DE RECOMMANDATION — LLM SCRAPER")
    report.append("=" * 60)
    report.append(f"Produit déclencheur : {original_product['product_name']}")
    report.append(f"Signal              : HIGH_SALES_GROWTH (+{original_product.get('growth_rate',0)*100:.0f}%)")
    report.append(f"Prévision           : {original_product.get('predicted_units_next_month','N/A')} unités/mois")
    report.append("")

    report.append(f"🟢 RECOMMANDÉS POUR AJOUT — validation manuelle requise ({len(to_add)}) :")
    report.append("-" * 40)
    for p in to_add:
        b = p.get("score_breakdown", {})
        report.append(f"  #{p.get('rank', '?')} [{p.get('score', 0)}/100] {p.get('name', 'N/A')}")
        report.append(f"      Prix   : {p.get('price', 'N/A')} ({p.get('source', 'N/A')})")
        report.append(f"      Détail : similarité {b.get('similarite', 0)}/40 · données {b.get('completude', 0)}/30 "
                      f"· source {b.get('source', 0)}/20 · prix {b.get('coherence_prix', 0)}/10")
        report.append(f"      Raison : {p.get('recommendation', '')}")
        report.append(f"      URL    : {p.get('url', 'N/A')}")
        report.append("")

    if to_watch:
        report.append(f"🟡 À EXAMINER ({len(to_watch)}) :")
        report.append("-" * 40)
        for p in to_watch:
            report.append(f"  #{p.get('rank', '?')} [{p.get('score', 0)}/100] {p.get('name', 'N/A')} — {p.get('recommendation', '')}")
        report.append("")

    report.append("=" * 60)
    return "\n".join(report)


def rank_and_report(parsed_products: list[dict], original_product: dict, top_n: int = 5) -> dict:
    """Orchestre le ranking et génère le rapport final."""

    print("\n🏆 Démarrage du Ranker hybride...\n")

    ranked = rank_products_with_llm(parsed_products, original_product, top_n)
    report = generate_recommendation_report(ranked, original_product)

    print("\n" + report)

    return {
        "ranked_products": ranked,
        "report"         : report,
        "summary"        : {
            "total_scored" : len(ranked),
            "recommended"  : len([p for p in ranked if p.get("suggested_action") == "RECOMMANDE"]),
            "to_review"    : len([p for p in ranked if p.get("suggested_action") == "A_EXAMINER"]),
            "to_ignore"    : len([p for p in ranked if p.get("suggested_action") == "IGNORER"]),
        }
    }


# ─── Test ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":

    mock_parsed_products = [
        {"name": "Pepsi 1L", "price": "2.500 DT", "price_value": 2.5, "currency": "DT",
         "url": "https://www.tayara.tn/item/pepsi-1l", "image": "https://img.tayara.tn/pepsi.jpg",
         "source": "tayara.tn", "is_similar": True,
         "similarity_reason": "Boisson gazeuse format 1L", "missing_info": []},
        {"name": "Fanta Orange 1L", "price": "N/A", "price_value": 0.0, "currency": "DT",
         "url": "https://www.tayara.tn/item/fanta-1l", "image": "N/A",
         "source": "tayara.tn", "is_similar": True,
         "similarity_reason": "Boisson gazeuse même famille", "missing_info": ["prix", "image"]},
    ]

    mock_original = {
        "product_name"              : "Coca Cola 1L",
        "category"                  : "Boissons",
        "signal"                    : "HIGH_SALES_GROWTH",
        "growth_rate"               : 0.45,
        "unit_price"                : 2.8,
        "predicted_units_next_month": 1200
    }

    result = rank_and_report(mock_parsed_products, mock_original, top_n=5)
    print(json.dumps(result["summary"], indent=2, ensure_ascii=False))
