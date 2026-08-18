"""
FONCTION D'EMBEDDING PARTAGÉE — utilisée par l'indexation ET la recherche.

Pourquoi ce module existe :
  - Le défaut de ChromaDB (all-MiniLM-L6-v2) est entraîné surtout sur de
    l'ANGLAIS. Sur un catalogue et des questions en français, la pertinence
    est médiocre — et comme ChromaDB retourne toujours les top-N même
    mauvais, le LLM recevait des produits hors sujet comme "faits vérifiés".
  - Le modèle utilisé ici est MULTILINGUE (dont le français), léger, et
    tourne en local via ONNX (fastembed), sans PyTorch ni GPU.

RÈGLE ABSOLUE : le même modèle doit servir à l'indexation et à la requête.
C'est pour ça que build_vector_index.py et rag_search.py importent tous les
deux CE module au lieu de laisser ChromaDB choisir son défaut.
Si tu changes MODELE_EMBEDDING, ré-exécute build_vector_index.py.
"""

import warnings

# Warning fastembed sans conséquence ici : l'indexation ET la recherche
# utilisent la même version, donc le pooling est cohérent des deux côtés.
warnings.filterwarnings("ignore", message=".*mean pooling instead of CLS.*")

from fastembed import TextEmbedding

MODELE_EMBEDDING = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"

_modele = None


# Cache DURABLE hors du dossier temporaire ET hors OneDrive : par défaut
# fastembed met le modèle dans %TEMP% (que Windows nettoie -> cache corrompu,
# ONNXRuntimeError, plus AUCUNE recherche sémantique, constaté en test), et
# un cache dans le dossier OneDrive ferait synchroniser ~250 Mo de modèle.
import os

_CACHE_MODELE = os.path.join(os.path.expanduser("~"), ".cache", "fastembed_rag")


def _obtenir_modele():
    """Singleton : le modèle n'est chargé qu'une fois par processus."""
    global _modele
    if _modele is None:
        _modele = TextEmbedding(model_name=MODELE_EMBEDDING, cache_dir=_CACHE_MODELE)
    return _modele


def embed_documents(textes):
    """Embeddings des textes produits (à l'indexation)."""
    return [vecteur.tolist() for vecteur in _obtenir_modele().embed(textes)]


def embed_query(texte):
    """Embedding d'une question utilisateur (à la recherche)."""
    return list(_obtenir_modele().query_embed([texte]))[0].tolist()
