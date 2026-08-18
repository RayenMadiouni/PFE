"""
Étape 1 : Générateur de requêtes de recherche via LLM (Groq - gratuit)
Quand HIGH_SALES_GROWTH est détecté, ce module génère des
requêtes intelligentes pour chercher des produits similaires.
"""

import json
import os
from groq import Groq

from llm_scraper.groq_utils import groq_json

api_key = os.environ.get("GROQ_API_KEY")
if not api_key:
    raise ValueError("❌ GROQ_API_KEY manquante ! Lance : $env:GROQ_API_KEY='gsk_...'")
client = Groq(api_key=api_key)


def generate_search_queries(product_name: str, category: str, brand: str = None) -> dict:
    """
    Utilise Groq (llama-3.3) pour générer des requêtes de recherche
    adaptées à plusieurs sites e-commerce.
    """

    prompt = f"""Tu es un expert en e-commerce. Un produit est en forte croissance dans notre ERP.

Produit : {product_name}
Catégorie : {category}
Marque : {brand or "Non spécifiée"}

Génère des requêtes de recherche optimisées pour trouver des produits SIMILAIRES à ajouter au catalogue.
Retourne UNIQUEMENT un JSON valide avec cette structure exacte, sans texte avant ou après :

{{
  "product_analysis": {{
    "type": "type principal du produit",
    "key_features": ["feature1", "feature2"],
    "target_audience": "description de la cible"
  }},
  "search_queries": {{
    "jumia": "requête optimisée pour Jumia Tunisie",
    "tayara": "requête optimisée pour Tayara.tn",
    "amazon": "requête en anglais pour Amazon",
    "generic": "requête générique pour Google Shopping"
  }},
  "similar_product_criteria": {{
    "must_have": ["critère obligatoire 1", "critère obligatoire 2"],
    "nice_to_have": ["critère optionnel 1"],
    "price_range_multiplier": 0.8
  }}
}}"""

    return groq_json(
        client,
        model="llama-3.3-70b-versatile",
        prompt=prompt,
        max_tokens=1000,
        temperature=0.1,
    )


def trigger_scraper_on_high_growth(prediction_result: dict) -> dict | None:
    """
    Point d'entrée appelé par le module ML quand HIGH_SALES_GROWTH est détecté.
    """

    if prediction_result.get("signal") != "HIGH_SALES_GROWTH":
        return None

    print(f"\n🚀 HIGH_SALES_GROWTH détecté pour : {prediction_result['product_name']}")
    print(f"   Croissance : +{prediction_result.get('growth_rate', 0)*100:.1f}%")
    print(f"   Génération des requêtes de recherche...\n")

    queries = generate_search_queries(
        product_name=prediction_result["product_name"],
        category=prediction_result.get("category", "Général"),
        brand=prediction_result.get("brand")
    )

    return {
        "trigger"          : prediction_result,
        "generated_queries": queries,
        "status"           : "queries_ready"
    }


# ─── Test ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":

    mock_prediction = {
        "product_id"                : 42,
        "product_name"              : "Coca Cola 1L",
        "category"                  : "Boissons",
        "brand"                     : "Coca-Cola",
        "signal"                    : "HIGH_SALES_GROWTH",
        "growth_rate"               : 0.45,
        "predicted_units_next_month": 1200
    }

    result = trigger_scraper_on_high_growth(mock_prediction)

    if result:
        print("✅ Requêtes générées avec succès :")
        print(json.dumps(result["generated_queries"], indent=2, ensure_ascii=False))
