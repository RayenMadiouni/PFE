"""
Indexation ChromaDB — VERSION MINIMALE.

ChromaDB ne stocke QUE :
  - l'embedding du texte stable (nom, marque, caractéristiques — jamais prix/stock)
  - product_id (pour retrouver le produit dans la base source)
  - category (seul filtre "sûr" à garder ici, car il ne change quasiment jamais)

Toute autre donnée (prix, stock, promo, description complète...) est lue en
DIRECT depuis produits_source.db au moment de la requête. Cette base n'a donc
JAMAIS besoin d'être mise à jour quand un prix ou un stock change — seule la
base source (produits_source.db, ou ta vraie base en production) bouge.

Les embeddings sont calculés par le module partagé `embeddings.py` (modèle
multilingue explicite) et passés directement à ChromaDB — on ne laisse JAMAIS
ChromaDB utiliser son modèle par défaut (anglophone).

Ré-exécuter ce script est nécessaire seulement quand :
  - un nouveau produit est ajouté au catalogue
  - un produit est retiré du catalogue
  - un attribut STABLE change vraiment (matière, nom, caractéristiques techniques)
  - le modèle d'embedding change (embeddings.MODELE_EMBEDDING)
Pas quand prix/stock/promo changent.
"""

import json
import os
import sqlite3

import chromadb

import embeddings

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "produits_source.db")
CHROMA_PATH = os.path.join(BASE_DIR, "chroma_db")
COLLECTION_NAME = "produits_ecommerce"
BATCH_SIZE = 64


def lire_tous_les_produits_source():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT product_id, category, data_json FROM produits")
    lignes = cur.fetchall()
    conn.close()
    return [(pid, cat, json.loads(data)) for pid, cat, data in lignes]


def construire_texte_stable(produit):
    """Texte à embedder : uniquement les attributs qui ne varient pas au jour
    le jour (nom, marque, description, caractéristiques par catégorie).
    Ne contient jamais prix, stock, promo.
    """
    attrs = produit.get("attributs_categorie", {})
    parties = [
        f"{produit.get('nom', '')} de la marque {produit.get('brand', '')}.",
        produit.get("description_courte", ""),
    ]
    for cle, valeur in attrs.items():
        if isinstance(valeur, dict):
            sous_parties = "; ".join(f"{k}: {v}" for k, v in valeur.items())
            parties.append(f"{cle.replace('_', ' ')} : {sous_parties}")
        elif isinstance(valeur, list):
            if valeur and isinstance(valeur[0], dict):
                cles_stables = [k for k in valeur[0].keys() if k not in ("stock", "code_barre")]
                valeurs_uniques = sorted({
                    ", ".join(f"{k}={v[k]}" for k in cles_stables) for v in valeur
                })
                parties.append(f"{cle.replace('_', ' ')} : {' / '.join(valeurs_uniques)}")
            else:
                parties.append(f"{cle.replace('_', ' ')} : {', '.join(str(v) for v in valeur)}")
        else:
            parties.append(f"{cle.replace('_', ' ')} : {valeur}")
    return " ".join(str(p) for p in parties if p)


def indexer_tout():
    """Indexation complète — à lancer une fois au démarrage, puis seulement
    quand des produits sont ajoutés/retirés/modifiés structurellement.
    """
    produits = lire_tous_les_produits_source()
    print(f"Produits à indexer : {len(produits)}")

    chroma_client = chromadb.PersistentClient(path=CHROMA_PATH)
    try:
        chroma_client.delete_collection(COLLECTION_NAME)
    except Exception:
        pass
    collection = chroma_client.create_collection(
        name=COLLECTION_NAME,
        metadata={
            "hnsw:space": "cosine",
            # Trace du modèle utilisé, pour détecter un mismatch si on change
            # de modèle sans réindexer :
            "modele_embedding": embeddings.MODELE_EMBEDDING,
        },
    )

    total = len(produits)
    for i in range(0, total, BATCH_SIZE):
        batch = produits[i : i + BATCH_SIZE]
        ids = [pid for pid, _, _ in batch]
        textes_stables = [construire_texte_stable(p) for _, _, p in batch]
        vecteurs = embeddings.embed_documents(textes_stables)
        # Seules métadonnées gardées : category (stable, utile pour filtrer par rayon)
        metadatas = [{"category": cat} for _, cat, _ in batch]

        collection.add(
            ids=ids,
            documents=textes_stables,
            embeddings=vecteurs,
            metadatas=metadatas,
        )
        print(f"  Indexé {min(i + BATCH_SIZE, total)}/{total}")

    print(f"\nIndexation terminée. Collection '{COLLECTION_NAME}' : {collection.count()} produits.")
    print(f"Modèle d'embedding : {embeddings.MODELE_EMBEDDING}")
    return collection


def indexer_produit_unique(product_id):
    """Indexation INCRÉMENTALE : à appeler quand un seul produit est ajouté
    ou modifié structurellement (pas pour un simple changement de prix/stock).
    """
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT category, data_json FROM produits WHERE product_id = ?", (product_id,))
    ligne = cur.fetchone()
    conn.close()
    if not ligne:
        raise ValueError(f"Produit {product_id} introuvable dans la base source.")

    category, data_json = ligne
    produit = json.loads(data_json)
    texte_stable = construire_texte_stable(produit)
    vecteur = embeddings.embed_documents([texte_stable])[0]

    chroma_client = chromadb.PersistentClient(path=CHROMA_PATH)
    collection = chroma_client.get_collection(COLLECTION_NAME)
    collection.upsert(
        ids=[product_id],
        documents=[texte_stable],
        embeddings=[vecteur],
        metadatas=[{"category": category}],
    )
    print(f"Produit {product_id} indexé/mis à jour dans ChromaDB.")


def supprimer_produit_index(product_id):
    """À appeler quand un produit est retiré du catalogue."""
    chroma_client = chromadb.PersistentClient(path=CHROMA_PATH)
    collection = chroma_client.get_collection(COLLECTION_NAME)
    collection.delete(ids=[product_id])
    print(f"Produit {product_id} retiré de ChromaDB.")


if __name__ == "__main__":
    indexer_tout()
