"""
Attribue automatiquement une image à chaque produit MongoDB qui n'en a
pas : recherche d'images DuckDuckGo (ddgs.images — gratuit) sur le nom
du produit, puis PUT /api/products/{id} avec le champ imageUrl.

Prérequis : Spring Boot recompilé avec le champ imageUrl dans Product.java.
Le script le vérifie après la première mise à jour et s'arrête sinon.

Usage :  python seed_product_images.py
"""

import time

import requests
from ddgs import DDGS

API_URL = "http://localhost:8089/api/products"
PAUSE_S = 4       # entre deux produits (anti rate-limit DDGS)
MAX_TRIES = 3     # tentatives par produit, attente croissante


def find_image(name: str) -> str | None:
    # Tentatives : requête complète, puis simplifiée (4 premiers mots)
    queries = [f"{name} produit", " ".join(name.split()[:4])]
    for attempt in range(1, MAX_TRIES + 1):
        query = queries[min(attempt - 1, len(queries) - 1)]
        try:
            with DDGS() as ddgs:
                results = list(ddgs.images(query, max_results=5))
            for r in results:
                url = r.get("image") or r.get("thumbnail")
                if isinstance(url, str) and url.startswith("http"):
                    return url
        except Exception as e:
            print(f"    ⚠️  DDGS images ({attempt}/{MAX_TRIES}) : {e}")
        if attempt < MAX_TRIES:
            time.sleep(5 * attempt)  # 5 s puis 10 s
    return None


def main():
    try:
        products = requests.get(API_URL, timeout=5).json()
    except requests.exceptions.RequestException as e:
        print(f"❌ Spring Boot injoignable : {e}")
        return

    todo = [p for p in products if not p.get("imageUrl")]
    print(f"{len(products)} produits en base — {len(todo)} sans image.\n")

    updated, failed = 0, 0
    for i, p in enumerate(todo):
        name = p.get("name") or ""
        print(f"  🔍 [{i + 1}/{len(todo)}] {name[:55]}")
        image = find_image(name)
        if not image:
            print("    ❌ aucune image trouvée")
            failed += 1
            time.sleep(PAUSE_S)
            continue

        payload = {**p, "imageUrl": image}
        try:
            resp = requests.put(f"{API_URL}/{p['id']}", json=payload, timeout=5)
            resp.raise_for_status()
            saved = resp.json()
        except requests.exceptions.RequestException as e:
            print(f"    ❌ PUT échoué : {e}")
            failed += 1
            time.sleep(PAUSE_S)
            continue

        # Vérification : Spring Boot connaît-il le champ imageUrl ?
        if not saved.get("imageUrl"):
            print("\n❌ Le champ imageUrl n'est pas persisté par Spring Boot.")
            print("   Recompilez/redémarrez le backend (Product.java a été modifié),")
            print("   puis relancez ce script.")
            return

        print(f"    ✅ {image[:70]}")
        updated += 1
        time.sleep(PAUSE_S)

    print(f"\n✅ Terminé : {updated} images ajoutées, {failed} échecs, "
          f"{len(products) - len(todo)} avaient déjà une image.")


if __name__ == "__main__":
    main()
