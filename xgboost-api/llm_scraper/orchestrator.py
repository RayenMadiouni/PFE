"""
LLM Scraper — Orchestrateur principal
Connecte les 5 étapes de bout en bout :
  Étape 1 : query_generator  → génère les requêtes
  Étape 2 : scraper          → collecte les données brutes
  Étape 3 : llm_parser       → nettoie et structure
  Étape 4 : llm_ranker       → score et classe
  Étape 5 : erp_connector    → POST localhost:8089/api/products (Spring Boot)
"""

from llm_scraper.query_generator import trigger_scraper_on_high_growth
from llm_scraper.scraper         import scrape_all_sites
from llm_scraper.page_enricher   import enrich_all_results
from llm_scraper.llm_parser      import parse_all_results
from llm_scraper.llm_ranker      import rank_and_report
from llm_scraper.erp_connector   import send_to_erp


def run_llm_scraper(prediction_result: dict) -> dict | None:
    """
    Point d'entrée unique appelé par le module ML.

    Args:
        prediction_result : résultat du modèle ML, ex:
        {
            "product_id"                : 42,
            "product_name"              : "Coca Cola 1L",
            "category"                  : "Boissons",
            "brand"                     : "Coca-Cola",
            "signal"                    : "HIGH_SALES_GROWTH",
            "growth_rate"               : 0.45,
            "predicted_units_next_month": 1200
        }

    Returns:
        Rapport complet ou None si signal != HIGH_SALES_GROWTH
    """

    print("\n" + "=" * 60)
    print("🤖 LLM SCRAPER — DÉMARRAGE")
    print("=" * 60)

    # ── Étape 1 : Générer les requêtes ──────────────────────────
    step1 = trigger_scraper_on_high_growth(prediction_result)
    if not step1:
        return None

    queries      = step1["generated_queries"]["search_queries"]
    gen_queries  = step1["generated_queries"]

    # ── Étape 2 : Scraper les sites ─────────────────────────────
    raw_results = scrape_all_sites(queries, max_per_site=10)

    # ── Étape 2 bis : Enrichir les pages (prix, images, JSON-LD) ─
    raw_results = enrich_all_results(raw_results)

    # ── Étape 3 : Parser et nettoyer ────────────────────────────
    parsed_products = parse_all_results(
        raw_results=raw_results,
        original_product=prediction_result,
        generated_queries=gen_queries
    )

    if not parsed_products:
        print("⚠️  Aucun produit similaire trouvé — fin du scraper")
        return None

    # ── Étape 4 : Scorer et classer ─────────────────────────────
    ranking_result = rank_and_report(
        parsed_products=parsed_products,
        original_product=prediction_result,
        top_n=5
    )

    # ── Étape 5 : Envoyer vers Spring Boot ──────────────────────
    erp_report = send_to_erp(
        ranked_products=ranking_result["ranked_products"],
        original_product=prediction_result
    )

    # ── Rapport final ────────────────────────────────────────────
    final_report = {
        "product_trigger" : prediction_result["product_name"],
        "signal"          : prediction_result["signal"],
        "etape1_queries"  : queries,
        "etape2_raw_count": sum(len(v) for v in raw_results.values()),
        "etape3_parsed"   : len(parsed_products),
        "etape4_ranked"   : ranking_result["summary"],
        "etape5_erp"      : erp_report,
    }

    print("\n" + "=" * 60)
    print("✅ LLM SCRAPER — TERMINÉ")
    print("=" * 60)

    return final_report


# ─── Test ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import json

    prediction = {
        "product_id"                : 42,
        "product_name"              : "Coca Cola 1L",
        "category"                  : "Boissons",
        "brand"                     : "Coca-Cola",
        "signal"                    : "HIGH_SALES_GROWTH",
        "growth_rate"               : 0.45,
        "predicted_units_next_month": 1200
    }

    report = run_llm_scraper(prediction)

    if report:
        print("\n📊 Rapport final :")
        print(json.dumps(report, indent=2, ensure_ascii=False))
