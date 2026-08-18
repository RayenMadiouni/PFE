"""
Étape 2 : Scraper via DDGS (DuckDuckGo)
- Recherche par mots-clés produit puis filtrage par domaine
- Retry automatique si DDGS rate-limite ou échoue ponctuellement
- Les résultats hors domaine ne sont plus jetés : ils sont reversés
  dans le pot "generic" (dédupliqués par URL)
"""

import time
from urllib.parse import urlparse

from ddgs import DDGS

MAX_SEARCH_RETRIES = 3


def _host_matches(url: str, domain: str) -> bool:
    """
    True si le hostname réel de l'URL est `domain` ou un de ses sous-domaines.
    Contrairement à `domain in url`, ne matche ni "not-amazon.com" ni une URL
    contenant le domaine dans son chemin ou ses paramètres.
    """
    try:
        host = (urlparse(url).hostname or "").lower()
    except ValueError:
        return False
    domain = domain.lower()
    return host == domain or host.endswith("." + domain)

SITES = [
    ("tayara", "tayara.tn", "Tayara"),
    ("jumia", "jumia.com.tn", "Jumia"),
    ("amazon", "amazon.com", "Amazon"),
]


# ─── Recherche DDGS avec retry ────────────────────────────────────────────────

def search_products(query: str, max_results: int = 10) -> list[dict]:
    """
    Recherche générale via DDGS et retourne les résultats bruts.
    Réessaie jusqu'à MAX_SEARCH_RETRIES fois en cas d'erreur (rate limit DDGS…).
    """
    for attempt in range(1, MAX_SEARCH_RETRIES + 1):
        try:
            with DDGS() as ddgs:
                results = list(ddgs.text(query, max_results=max_results))
            return [
                {
                    "name"   : r.get("title", "N/A"),
                    "price"  : "N/A",
                    "url"    : r.get("href", "N/A"),
                    "image"  : "N/A",
                    "snippet": r.get("body", ""),
                    "source" : "web",
                }
                for r in results
            ]
        except Exception as e:
            print(f"  ⚠️  Erreur DDGS (tentative {attempt}/{MAX_SEARCH_RETRIES}) : {e}")
            if attempt < MAX_SEARCH_RETRIES:
                time.sleep(2 * attempt)

    print("  ❌ DDGS indisponible pour cette requête — 0 résultat")
    return []


# ─── Fonction principale ──────────────────────────────────────────────────────

def scrape_all_sites(queries: dict, max_per_site: int = 8) -> dict:
    """
    Lance les recherches ciblées depuis les requêtes de l'Étape 1.

    Args:
        queries     : dict issu de query_generator
        max_per_site: nombre max de résultats par recherche

    Returns:
        Dict avec résultats bruts par site (+ pot "generic" enrichi des
        résultats hors domaine récupérés)
    """

    print("\n🕷️  Début du scraping via DDGS...\n")
    results = {}
    spillover = []  # résultats hors domaine, recyclés dans "generic"

    for key, domain, label in SITES:
        if key not in queries:
            continue
        print(f"  🔍 {label:<10} : '{queries[key]}'")
        raw = search_products(queries[key] + " " + domain, max_per_site)

        kept, rejected = [], []
        for p in raw:
            if _host_matches(p.get("url", ""), domain):
                kept.append({**p, "source": domain})
            else:
                rejected.append(p)
        spillover.extend(rejected)
        results[key] = kept
        print(f"  ✅ {label:<10} — {len(kept)} produits "
              f"(+{len(rejected)} hors domaine recyclés)")
        time.sleep(1.5)

    if "generic" in queries:
        print(f"  🔍 {'Général':<10} : '{queries['generic']}'")
        results["generic"] = [
            {**p, "source": "web"}
            for p in search_products(queries["generic"], max_per_site)
        ]
        print(f"  ✅ {'Général':<10} — {len(results['generic'])} produits")

    # ── Recyclage des hors-domaine dans "generic" (dédup par URL) ──
    # Plafonné : un pot trop gros multiplie les appels LLM du parser et
    # épuise le quota Groq du tier gratuit pour un gain marginal.
    MAX_GENERIC_POOL = 20
    results.setdefault("generic", [])
    seen_urls = {p.get("url") for site in results.values() for p in site}
    recycled = 0
    for p in spillover:
        if len(results["generic"]) >= MAX_GENERIC_POOL:
            break
        url = p.get("url")
        if url and url not in seen_urls:
            seen_urls.add(url)
            results["generic"].append({**p, "source": "web"})
            recycled += 1
    if recycled:
        print(f"  ♻️  {recycled} résultats hors domaine ajoutés au pot général")

    total = sum(len(v) for v in results.values())
    print(f"\n📦 Scraping terminé — {total} produits bruts collectés\n")

    return results


# ─── Test ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import json

    mock_queries = {
        "tayara" : "boissons sodas coca pepsi 1L",
        "jumia"  : "boissons gazeuses 1L bouteille",
        "amazon" : "carbonated soft drinks 1L bottles",
        "generic": "boissons gazeuses cola similaires coca cola",
    }

    raw_results = scrape_all_sites(mock_queries, max_per_site=8)

    for site, products in raw_results.items():
        print(f"\n--- {site.upper()} ({len(products)} produits) ---")
        for p in products[:2]:
            print(json.dumps(p, indent=2, ensure_ascii=False))
