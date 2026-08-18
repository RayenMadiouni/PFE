"""
Étape 5 : ERP Connector (Spring Boot + MongoDB)
AUCUN ajout automatique : tous les produits retenus par le ranker
(RECOMMANDE et A_EXAMINER) vont dans pending_validations.json pour
validation manuelle dans l'interface. Le POST /api/products n'est
déclenché que par l'action « Ajouter au catalogue » du manager
(endpoint /api/v1/validations/{id}/approve).
"""

import json
import requests
from datetime import datetime

from llm_scraper import pending_store


# ─── Configuration Spring Boot ────────────────────────────────────────────────

SPRING_CONFIG = {
    "base_url"       : "http://localhost:8089",
    "products_endpoint": "/api/products",
    "timeout"        : 10,
}

# Taux de conversion vers le dinar tunisien (catalogue en TND).
# Taux indicatifs statiques — à ajuster si besoin.
TND_RATES = {
    "TND": 1.0, "DT": 1.0, "DINAR": 1.0,
    "USD": 3.1, "$": 3.1,
    "EUR": 3.4, "€": 3.4,
    "GBP": 3.9, "£": 3.9,
}


def _price_in_tnd(product: dict) -> float:
    """
    Prix du produit converti en TND selon sa devise d'origine.
    Devise absente ou inconnue → 0.0 (prix non fiable) : on ne convertit
    JAMAIS à l'aveugle avec un taux de 1.0, sinon un prix en devise
    étrangère entrerait tel quel dans le catalogue TND.
    """
    value = product.get("price_value") or 0.0
    currency = str(product.get("currency") or "").strip().upper()
    rate = TND_RATES.get(currency)
    if rate is None:
        return 0.0
    return round(value * rate, 3)


# ─── Mapper un produit scraper → format Product Spring Boot ──────────────────

# Labels de saison EXACTS connus par l'encodeur du modèle ML
# (models/label_encoderss.pkl) — "All" serait silencieusement remplacé
# par 'automne' lors d'une future prédiction sur ce produit.
def _current_season(month: int) -> str:
    if month in (12, 1, 2):
        return "hiver"
    if month in (3, 4, 5):
        return "printemps"
    if month in (6, 7, 8):
        return "été"
    return "automne"


def map_to_product_dto(product: dict, original_product: dict) -> dict:
    """
    Convertit un produit ranké (Étape 4) vers le format
    exact du model Product Spring Boot / MongoDB.
    """
    now = datetime.now().isoformat()
    unit_price_tnd = _price_in_tnd(product)

    return {
        # Infos de base issues du scraper (prix converti en TND)
        "name"               : product.get("name", "Produit importé"),
        "unitPrice"          : unit_price_tnd,
        "costPrice"          : round(unit_price_tnd * 0.7, 2),  # marge 30% par défaut

        # Catégorie depuis le produit original, saison courante réelle
        "categoryEnc"        : original_product.get("category", "Général"),
        "seasonEnc"          : _current_season(datetime.now().month),

        # Stock initial conservateur
        "stockQty"           : 50,
        "daysOfStockRemaining": 30.0,

        # Ventes initiales à 0 (nouveau produit)
        "sales7d"            : 0.0,
        "sales30d"           : 0.0,
        "sales90d"           : 0.0,

        # Métriques qualité initiales
        "rating"             : 0.0,
        "reviewCount"        : 0,
        "month"              : datetime.now().month,

        # Marges et croissance
        "marginPct"          : 30.0,
        "salesGrowthRate"    : 0.0,

        # Image trouvée par l'enrichisseur de page (None si absente)
        "imageUrl"           : product.get("image") if product.get("image") not in (None, "N/A") else None,

        # Timestamps
        "createdAt"          : now,
        "updatedAt"          : now,

        # Métadonnées LLM Scraper (champs custom pour traçabilité)
        "_scraper_meta": {
            # Champs NON scrapés, remplis par des valeurs par défaut — le
            # manager doit savoir qu'ils sont estimés, pas réels.
            "estimated_fields": ["costPrice", "stockQty", "daysOfStockRemaining",
                                 "marginPct", "categoryEnc", "seasonEnc"],
            "source"          : product.get("source"),
            "score"           : product.get("score"),
            "recommendation"  : product.get("recommendation"),
            "source_url"      : product.get("url"),
            "image_url"       : product.get("image"),
            "triggered_by"    : original_product.get("product_name"),
            "growth_rate"     : original_product.get("growth_rate", 0),
            "auto_imported"   : True,
            "import_date"     : now,
        }
    }


# ─── Envoyer un produit vers Spring Boot ─────────────────────────────────────

def post_product_to_spring(product_dto: dict) -> dict | None:
    """
    POST /api/products vers Spring Boot.
    Retourne la réponse JSON ou None si échec.
    """
    url = SPRING_CONFIG["base_url"] + SPRING_CONFIG["products_endpoint"]

    # Retirer les métadonnées scraper avant envoi (champ custom)
    payload = {k: v for k, v in product_dto.items() if k != "_scraper_meta"}

    try:
        response = requests.post(
            url,
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=SPRING_CONFIG["timeout"]
        )
        response.raise_for_status()
        return response.json()

    except requests.exceptions.ConnectionError:
        print(f"  ❌ Spring Boot non joignable sur {url}")
        return None
    except requests.exceptions.HTTPError as e:
        print(f"  ❌ Erreur HTTP {response.status_code} : {e}")
        return None
    except Exception as e:
        print(f"  ❌ Erreur inattendue : {e}")
        return None


# ─── Logger pour validation manuelle ─────────────────────────────────────────

def log_pending_validation(product: dict, original_product: dict) -> None:
    """
    Sauvegarde les produits score 60-84 dans un fichier JSON
    pour validation manuelle par le manager.
    Anti-doublon : si un produit du même nom existe déjà dans le journal
    (quel que soit son statut), on ne le re-logge pas. Un produit que le
    manager a IGNORÉ ou déjà VALIDÉ ne doit pas revenir dans la file à
    chaque nouveau scrape — sa décision est définitive.
    """
    name = (product.get("name") or "").strip().lower()
    if name:
        for e in pending_store.read_entries():
            if (e.get("product_name") or "").strip().lower() == name:
                print(f"  ⏭️  Déjà dans le journal (statut {e.get('status')}) : "
                      f"'{product.get('name')}' — doublon ignoré")
                return

    entry = {
        "timestamp"       : datetime.now().isoformat(),
        "status"          : "EN_ATTENTE",
        "product_name"    : product.get("name"),
        "score"           : product.get("score"),
        "score_breakdown" : product.get("score_breakdown"),
        "suggested_action": product.get("suggested_action"),
        "price"           : product.get("price"),
        "source"          : product.get("source"),
        "url"             : product.get("url"),
        "image"           : product.get("image"),
        "recommendation"  : product.get("recommendation"),
        "triggered_by"    : original_product.get("product_name"),
        "action_required" : "Valider manuellement via POST /api/products",
        "ready_payload"   : map_to_product_dto(product, original_product),
    }

    pending_store.append_entry(entry)

    print(f"  📬 Loggé pour validation : '{product['name']}' (score={product['score']})")
    print(f"      → voir {pending_store.LOG_PATH}")


# ─── Connecteur principal ─────────────────────────────────────────────────────

def send_to_erp(ranked_products: list[dict], original_product: dict) -> dict:
    """
    Traite chaque produit ranké selon son score et l'envoie
    vers Spring Boot ou le log de validation.

    Args:
        ranked_products : produits classés (Étape 4)
        original_product: le produit ERP déclencheur

    Returns:
        Rapport d'exécution complet
    """

    print("\n🔌 ERP Connector → file de validation (aucun ajout automatique)\n")

    results = {
        "recommended": [],
        "pending"    : [],
        "ignored"    : [],
    }

    for product in ranked_products:
        action = product.get("suggested_action")
        score  = product.get("score", 0)
        name   = product.get("name", "N/A")

        if action == "RECOMMANDE":
            print(f"  🟢 Score {score}/100 — Recommandé (validation manuelle) : '{name}'")
            log_pending_validation(product, original_product)
            results["recommended"].append({"name": name, "score": score})

        elif action == "A_EXAMINER":
            print(f"  🟡 Score {score}/100 — À examiner : '{name}'")
            log_pending_validation(product, original_product)
            results["pending"].append({"name": name, "score": score})

        else:
            print(f"  🔴 Score {score}/100 — Ignoré : '{name}'")
            results["ignored"].append({"name": name, "score": score})

    # ── Résumé ──
    print(f"\n{'='*55}")
    print(f"✅ ERP Connector terminé (validation manuelle uniquement) :")
    print(f"   🟢 Recommandés  : {len(results['recommended'])}")
    print(f"   🟡 À examiner   : {len(results['pending'])}")
    print(f"   🔴 Ignorés      : {len(results['ignored'])}")
    print(f"{'='*55}\n")

    return results


# ─── Test ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":

    mock_ranked = [
        {
            "rank": 1, "name": "Coca-Cola Zero 1.5L",
            "price": "3.200 DT", "price_value": 3.2, "currency": "DT",
            "source": "jumia.com.tn", "score": 88,
            "url": "https://www.jumia.com.tn/coca-zero",
            "image": "https://tn.jumia.is/coca-zero.jpg",
            "recommendation": "Version sans sucre très demandée",
            "suggested_action": "AJOUTER_CATALOGUE"
        },
        {
            "rank": 2, "name": "Pepsi 1L",
            "price": "2.500 DT", "price_value": 2.5, "currency": "DT",
            "source": "tayara.tn", "score": 72,
            "url": "https://www.tayara.tn/item/pepsi-1l",
            "image": "https://img.tayara.tn/pepsi.jpg",
            "recommendation": "Concurrent direct, alternative populaire",
            "suggested_action": "SURVEILLER"
        },
        {
            "rank": 3, "name": "Fanta Orange 1L",
            "price": "N/A", "price_value": 0.0, "currency": "DT",
            "source": "tayara.tn", "score": 45,
            "url": "https://www.tayara.tn/item/fanta-1l",
            "image": "N/A",
            "recommendation": "Prix manquant, données incomplètes",
            "suggested_action": "IGNORER"
        },
    ]

    mock_original = {
        "product_name": "Coca Cola 1L",
        "category"    : "Boissons",
        "brand"       : "Coca-Cola",
        "signal"      : "HIGH_SALES_GROWTH",
        "growth_rate" : 0.45,
        "predicted_units_next_month": 1200
    }

    report = send_to_erp(mock_ranked, mock_original)
    print(json.dumps(report, indent=2, ensure_ascii=False))
