"""
Insère dans MongoDB (via Spring Booot :8089) les 18 produits tunisiens
qui servaient de données statiques à l'app mobile — pour que l'onglet
Produits soit 100 % dynamique.

Anti-doublon : un produit dont le nom existe déjà dans la base est sauté.

Usage :  python seed_demo_products.py
"""

import requests

API_URL = "http://localhost:8089/api/products"

# name, categoryEnc, seasonEnc, unitPrice, stockQty, sales30d, salesGrowthRate, rating
RAW = [
    ("Huile d'olive Chemlali 1L",       "Épicerie",   "fall",   28,  140, 320,  0.18, 4.8),
    ("Dattes Deglet Nour 500g",         "Épicerie",   "winter", 15,  260, 410,  0.24, 4.9),
    ("Harissa artisanale 200g",         "Épicerie",   "summer",  8,   85, 190, -0.06, 4.5),
    ("Miel de thym de Kroumirie 250g",  "Épicerie",   "spring", 34,   48, 120,  0.22, 4.7),
    ("Savon d'Alep 200g",               "Cosmétique", "winter", 12,    9,  75,  0.04, 4.4),
    ("Semoule fine 1kg",                "Épicerie",   "summer",  4,  300,  95, -0.12, 4.2),
    ("Couscous complet 1kg",            "Épicerie",   "winter",  6,   22, 210,  0.08, 4.6),
    ("Fouta tissée main",               "Textile",    "summer", 45,   60, 150,  0.35, 4.8),
    ("Poterie de Nabeul — bol",         "Artisanat",  "summer", 22,  110,  40, -0.15, 4.3),
    ("Ras el hanout 100g",              "Épicerie",   "winter",  9,   14, 130,  0.06, 4.5),
    ("Thé vert à la menthe 200g",       "Boissons",   "summer",  7,  190, 240,  0.11, 4.4),
    ("Makroudh de Kairouan 400g",       "Épicerie",   "spring", 18,   35,  88, -0.04, 4.6),
    ("Café turc moulu 250g",            "Boissons",   "winter", 16,   18, 160,  0.09, 4.7),
    ("Zgougou 500g",                    "Épicerie",   "winter", 11,   75,  25, -0.20, 4.1),
    ("Tapis kilim 120×180",             "Artisanat",  "fall",  320,   12,  18,  0.28, 4.9),
    ("Eau de fleur d'oranger 50cl",     "Cosmétique", "spring", 14,    8,  65,  0.07, 4.5),
    ("Amandes de Sfax 500g",            "Épicerie",   "fall",   26,   95, 175,  0.16, 4.8),
    ("Confiture de figues 370g",        "Épicerie",   "summer", 13,   55,  70, -0.08, 4.3),
]


def build_payload(name, cat, season, price, stock, s30, growth, rating):
    s7 = round(s30 / 4.0, 1)
    s90 = round(s30 * 2.9, 1)
    days = round(stock / (s30 / 30.0), 1) if s30 else 90.0
    return {
        "name"                : name,
        "categoryEnc"         : cat,
        "seasonEnc"           : season,
        "unitPrice"           : float(price),
        "costPrice"           : round(price * 0.7, 2),
        "stockQty"            : int(stock),
        "daysOfStockRemaining": min(days, 120.0),
        "sales7d"             : s7,
        "sales30d"            : float(s30),
        "sales90d"            : s90,
        "rating"              : float(rating),
        "reviewCount"         : int(rating * 30),
        "month"               : 8,
        "marginPct"           : 30.0,
        "salesGrowthRate"     : float(growth),
    }


def main():
    try:
        existing = requests.get(API_URL, timeout=5).json()
    except requests.exceptions.RequestException as e:
        print(f"❌ Spring Boot injoignable sur {API_URL} : {e}")
        print("   Démarrez le backend puis relancez ce script.")
        return

    existing_names = {(p.get("name") or "").strip().lower() for p in existing}
    print(f"{len(existing)} produits déjà en base — insertion des produits manquants...\n")

    added, skipped, errors = 0, 0, 0
    for row in RAW:
        payload = build_payload(*row)
        if payload["name"].strip().lower() in existing_names:
            print(f"  ⏭️  Déjà en base : {payload['name']}")
            skipped += 1
            continue
        try:
            res = requests.post(API_URL, json=payload, timeout=5)
            if res.status_code in (200, 201):
                print(f"  ✅ Ajouté : {payload['name']} ({payload['unitPrice']} TND)")
                added += 1
            else:
                print(f"  ❌ {payload['name']} — HTTP {res.status_code}")
                errors += 1
        except requests.exceptions.RequestException as e:
            print(f"  ❌ {payload['name']} — {e}")
            errors += 1

    print(f"\n✅ Terminé : {added} ajoutés, {skipped} déjà présents, {errors} erreurs.")


if __name__ == "__main__":
    main()
