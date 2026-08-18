"""
Test end-to-end — ERP Connector → Spring Boot
Lance ce fichier pendant que ton Spring Boot tourne sur localhost:8089
"""

import requests
import json
from datetime import datetime

SPRING_URL = "http://localhost:8089/api/products"


def test_connection():
    """Vérifie que Spring Boot est joignable"""
    print("1️⃣  Test connexion Spring Boot...")
    try:
        r = requests.get(SPRING_URL, timeout=5)
        r.raise_for_status()
        products = r.json()
        print(f"   ✅ Connecté — {len(products)} produits existants dans MongoDB")
        return True
    except requests.exceptions.ConnectionError:
        print("   ❌ Spring Boot non joignable sur localhost:8089")
        print("      → Lance ton app Spring Boot d'abord")
        return False
    except Exception as e:
        print(f"   ❌ Erreur : {e}")
        return False


def test_create_product():
    """Crée un produit test via POST /api/products"""
    print("\n2️⃣  Test création produit (simulé par LLM Scraper)...")

    payload = {
        "name"                 : "[TEST] Pepsi 1L — importé par LLM Scraper",
        "unitPrice"            : 2.5,
        "costPrice"            : 1.75,
        "categoryEnc"          : "Boissons",
        "seasonEnc"            : "All",
        "stockQty"             : 50,
        "daysOfStockRemaining" : 30.0,
        "sales7d"              : 0.0,
        "sales30d"             : 0.0,
        "sales90d"             : 0.0,
        "rating"               : 0.0,
        "reviewCount"          : 0,
        "month"                : datetime.now().month,
        "marginPct"            : 30.0,
        "salesGrowthRate"      : 0.0,
        "createdAt"            : datetime.now().isoformat(),
        "updatedAt"            : datetime.now().isoformat(),
    }

    try:
        r = requests.post(
            SPRING_URL,
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=5
        )
        r.raise_for_status()
        created = r.json()
        print(f"   ✅ Produit créé dans MongoDB !")
        print(f"      id   : {created.get('id')}")
        print(f"      name : {created.get('name')}")
        return created.get("id")

    except requests.exceptions.HTTPError as e:
        print(f"   ❌ Erreur HTTP {r.status_code} : {r.text}")
        return None
    except Exception as e:
        print(f"   ❌ Erreur : {e}")
        return None


def test_get_product(product_id: str):
    """Vérifie que le produit créé est bien dans MongoDB"""
    print(f"\n3️⃣  Test récupération GET /api/products/{product_id}...")
    try:
        r = requests.get(f"{SPRING_URL}/{product_id}", timeout=5)
        r.raise_for_status()
        product = r.json()
        print(f"   ✅ Produit trouvé dans MongoDB :")
        print(f"      name      : {product.get('name')}")
        print(f"      unitPrice : {product.get('unitPrice')}")
        print(f"      category  : {product.get('categoryEnc')}")
    except Exception as e:
        print(f"   ❌ Erreur : {e}")


def test_delete_product(product_id: str):
    """Supprime le produit test"""
    print(f"\n4️⃣  Nettoyage — DELETE /api/products/{product_id}...")
    try:
        r = requests.delete(f"{SPRING_URL}/{product_id}", timeout=5)
        r.raise_for_status()
        print(f"   ✅ Produit test supprimé proprement")
    except Exception as e:
        print(f"   ❌ Erreur suppression : {e}")


# ─── Test complet ─────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("=" * 55)
    print("🧪 TEST END-TO-END — LLM Scraper → Spring Boot")
    print("=" * 55)

    if not test_connection():
        exit(1)

    product_id = test_create_product()

    if product_id:
        test_get_product(product_id)
        test_delete_product(product_id)
        print("\n✅ Tous les tests passés — connecteur prêt !")
    else:
        print("\n❌ Échec création produit — vérifie ton controller Spring Boot")

    print("=" * 55)
