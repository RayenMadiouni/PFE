"""
Construit la BASE SOURCE DE VÉRITÉ (SQLite) à partir des fichiers JSON produits.

Cette base est celle que ton pipeline `update_data.py` doit mettre à jour à
chaque changement de prix/stock/produit. ChromaDB ne la touche JAMAIS.

En production, remplace SQLite par ta vraie base (PostgreSQL, MySQL...) —
le principe reste identique : une table produits, indexée par product_id,
qui est la SEULE source de vérité pour toute donnée volatile.
"""

import json
import os
import sqlite3

DOSSIER_DATA = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "produits_source.db")

FICHIERS_PRODUITS = [    
    "./Data/produits_vetements_200.json",
    "./Data/produits_vetements_200_batch2.json",
    "./Data/produits_alimentation_300.json",
    "./Data/produits_electronique_200.json",
    "./Data/produits_electronique_200_batch2.json",
]


def charger_tous_les_produits():
    tous = []
    for fichier in FICHIERS_PRODUITS:       
        chemin = os.path.join(DOSSIER_DATA, fichier)
        with open(chemin, encoding="utf-8") as f:
            tous.extend(json.load(f))
    return tous


def creer_base(produits):
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE produits (
            product_id TEXT PRIMARY KEY,
            category TEXT NOT NULL,
            data_json TEXT NOT NULL,
            derniere_modification TEXT
        )
    """)
    # Index déjà créé implicitement par PRIMARY KEY, mais utile de le nommer
    # explicitement si tu migres vers Postgres :
    # CREATE INDEX idx_product_id ON produits(product_id);

    for p in produits:
        cur.execute(
            "INSERT INTO produits (product_id, category, data_json, derniere_modification) VALUES (?, ?, ?, datetime('now'))",
            (p["product_id"], p["category"], json.dumps(p, ensure_ascii=False)),
        )

    conn.commit()
    conn.close()
    print(f"Base source créée : {DB_PATH} ({len(produits)} produits)")


if __name__ == "__main__":
    produits = charger_tous_les_produits()
    creer_base(produits)
