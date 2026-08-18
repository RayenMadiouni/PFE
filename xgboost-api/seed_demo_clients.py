"""
Insère dans MongoDB (via Spring Boot :8089) les 16 clients tunisiens
qui servaient de données statiques à l'app mobile — pour que l'onglet
Clients soit 100 % dynamique.

Anti-doublon : un client dont l'email existe déjà dans la base est sauté.

Usage :  python seed_demo_clients.py
"""

import requests

API_URL = "http://localhost:8089/api/clients"

CLIENTS = [
    {"name": "Ahmed Ben Salah",        "email": "ahmed.bensalah@gmail.com",    "phone": "+216 22 415 890", "region": "Tunis",    "segment": "B2C", "customerType": "returning", "totalPurchases": 14},
    {"name": "Fatma Trabelsi",         "email": "fatma.trabelsi@yahoo.fr",     "phone": "+216 98 220 143", "region": "Sfax",     "segment": "B2C", "customerType": "returning", "totalPurchases": 8},
    {"name": "Carthage Distribution",  "email": "contact@carthagedistrib.tn",  "phone": "+216 71 845 200", "region": "Tunis",    "segment": "B2B", "customerType": "returning", "totalPurchases": 62},
    {"name": "Mongi Gharbi",           "email": "mongi.gharbi@gmail.com",      "phone": "+216 55 302 774", "region": "Sousse",   "segment": "B2C", "customerType": "new",       "totalPurchases": 5},
    {"name": "Leïla Bouazizi",         "email": "leila.bouazizi@outlook.com",  "phone": "+216 20 118 365", "region": "Nabeul",   "segment": "B2C", "customerType": "returning", "totalPurchases": 21},
    {"name": "Épicerie du Sahel",      "email": "gerant@epiceriesahel.tn",     "phone": "+216 73 460 912", "region": "Monastir", "segment": "B2B", "customerType": "returning", "totalPurchases": 48},
    {"name": "Sana Mejri",             "email": "sana.mejri@gmail.com",        "phone": "+216 97 534 621", "region": "Ariana",   "segment": "B2C", "customerType": "returning", "totalPurchases": 11},
    {"name": "Karim Jlassi",           "email": "karim.jlassi@gmail.com",      "phone": "+216 23 774 508", "region": "Bizerte",  "segment": "B2C", "customerType": "new",       "totalPurchases": 3},
    {"name": "SARL Médina Market",     "email": "achats@medinamarket.tn",      "phone": "+216 71 332 645", "region": "Tunis",    "segment": "B2B", "customerType": "returning", "totalPurchases": 87},
    {"name": "Nadia Hammami",          "email": "nadia.hammami@gmail.com",     "phone": "+216 58 906 234", "region": "Kairouan", "segment": "B2C", "customerType": "returning", "totalPurchases": 9},
    {"name": "Youssef Ben Amor",       "email": "youssef.benamor@hotmail.fr",  "phone": "+216 21 640 187", "region": "Gabès",    "segment": "B2C", "customerType": "new",       "totalPurchases": 6},
    {"name": "Coopérative El Izdihar", "email": "coop.elizdihar@planet.tn",    "phone": "+216 76 210 455", "region": "Médenine", "segment": "B2B", "customerType": "returning", "totalPurchases": 34},
    {"name": "Rim Chaabane",           "email": "rim.chaabane@gmail.com",      "phone": "+216 94 782 310", "region": "Sousse",   "segment": "B2C", "customerType": "returning", "totalPurchases": 17},
    {"name": "Hichem Baccouche",       "email": "hichem.bacc@gmail.com",       "phone": "+216 26 453 098", "region": "Sfax",     "segment": "B2C", "customerType": "returning", "totalPurchases": 12},
    {"name": "Boutique Sidi Bou",      "email": "hello@sidibou.tn",            "phone": "+216 71 748 366", "region": "Tunis",    "segment": "B2B", "customerType": "returning", "totalPurchases": 29},
    {"name": "Amel Zouari",            "email": "amel.zouari@gmail.com",       "phone": "+216 50 217 843", "region": "Nabeul",   "segment": "B2C", "customerType": "new",       "totalPurchases": 7},
]


def main():
    try:
        existing = requests.get(API_URL, timeout=5).json()
    except requests.exceptions.RequestException as e:
        print(f"❌ Spring Boot injoignable sur {API_URL} : {e}")
        print("   Démarrez le backend puis relancez ce script.")
        return

    existing_emails = {(c.get("email") or "").strip().lower() for c in existing}
    print(f"{len(existing)} clients déjà en base — insertion des clients manquants...\n")

    added, skipped, errors = 0, 0, 0
    for client in CLIENTS:
        if client["email"].strip().lower() in existing_emails:
            print(f"  ⏭️  Déjà en base : {client['name']}")
            skipped += 1
            continue
        try:
            res = requests.post(API_URL, json=client, timeout=5)
            if res.status_code in (200, 201):
                print(f"  ✅ Ajouté : {client['name']} ({client['segment']}, {client['region']})")
                added += 1
            else:
                print(f"  ❌ {client['name']} — HTTP {res.status_code}")
                errors += 1
        except requests.exceptions.RequestException as e:
            print(f"  ❌ {client['name']} — {e}")
            errors += 1

    print(f"\n✅ Terminé : {added} ajoutés, {skipped} déjà présents, {errors} erreurs.")


if __name__ == "__main__":
    main()
