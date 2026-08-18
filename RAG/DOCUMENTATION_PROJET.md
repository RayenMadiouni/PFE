# Chatbot RAG E-commerce — Documentation complète du projet

> Document de référence : architecture, rôle de chaque fichier, et cheminement
> **pas à pas** d'un exemple réel pour chaque type de question.
> Les réponses montrées sont de vraies réponses issues des tests
> (`resultats_tests_questions.txt`).

---

## 1. Vue d'ensemble

Le projet est un chatbot pour boutique en ligne basé sur une architecture
**RAG (Retrieval-Augmented Generation)** avec un principe central :

> **Le LLM ne répond JAMAIS de mémoire. Il reçoit toujours des FAITS
> récupérés depuis une source vérifiée, et il n'a le droit de répondre
> qu'à partir de ces faits.**

Et un deuxième principe, appris pendant les tests :

> **Tout ce qui peut être fait par du code déterministe (classements, FAQ,
> détection de références) est fait par du code — le LLM n'intervient que
> là où il est irremplaçable (comprendre la question, rédiger la réponse).**

### Schéma général du pipeline

```
                        Question du client
                               │
                               ▼
              ┌─────────────────────────────────┐
              │ 1. ROUTEUR D'INTENTION           │  intent_router.py
              │ LLM léger (llama-3.1-8b-instant) │  + garde-fous en code
              │ → catégorie + entités            │
              └─────────────────────────────────┘
                               │
     ┌──────────┬──────────────┼──────────────┬──────────────┬─────────────┐
     ▼          ▼              ▼              ▼              ▼             ▼
 SALUTATION  RECHERCHE     INFO/STOCK/     CLASSEMENT      FAQ         HORS
  AUTRE      _PRODUIT      PRIX_PRODUIT    _PRODUIT     (commande,   PÉRIMÈTRE
     │          │              │              │          livraison,  (colis,
     │          ▼              ▼              ▼          retours)    historique
     │     Recherche       Lookup SQL     Agrégat SQL       │         prix)
     │     HYBRIDE         du produit     (tri en code)     │            │
     │     (nom + vecteur) précis             │             │            │
     │     + lookup live       │              │             │            │
     │          │              │              ▼             ▼            ▼
     │          │              │         Réponse         Réponse      Réponse
     │          │              │         construite      servie       honnête
     │          │              │         PAR LE CODE     MOT POUR     pré-écrite
     │          │              │         (pas de LLM)    MOT          (pas de LLM)
     │          ▼              ▼
     │      Contexte = FAITS uniquement (données fraîches)
     │                         │
     │                         ▼
     │       ┌────────────────────────────────────┐
     │       │ 2. GÉNÉRATION LLM                   │  orchestrator.py
     │       │ llama-3.3-70b (secours : 8b)        │
     │       │ température 0, prompt strict :      │
     │       │ "réponds UNIQUEMENT avec les faits" │
     │       └────────────────────────────────────┘
     │                         │
     │                         ▼
     │       ┌────────────────────────────────────┐
     │       │ 3. VÉRIFICATION DES PRIX            │
     │       │ chaque montant cité doit exister    │
     │       │ dans le contexte, sinon régénéré    │
     │       └────────────────────────────────────┘
     │                         │
     ▼                         ▼
 Réponse fixe          Réponse au client
                               │
                               ▼
              ┌─────────────────────────────────┐
              │ 4. MÉMOIRE DE SESSION            │
              │ dernier produit discuté +        │
              │ derniers produits montrés        │
              │ (pour "ce produit", "il"...)     │
              └─────────────────────────────────┘
```

---

## 2. Les deux bases de données (le cœur de l'architecture)

### Pourquoi deux bases ?

Le problème : les **prix, stocks et promos changent en continu**, mais une
base vectorielle est lente et coûteuse à mettre à jour (il faut ré-embedder).
Si on vectorisait le prix, le chatbot répondrait avec des prix périmés.

La solution : **séparation stricte entre données STABLES et VOLATILES.**

| | `produits_source.db` (SQLite) | `chroma_db/` (ChromaDB) |
|---|---|---|
| **Rôle** | SEULE source de vérité | Index de recherche sémantique |
| **Contenu** | TOUT (prix, stock, promo, attributs, avis...) | Uniquement : embedding du texte stable + `product_id` + `category` |
| **Mis à jour** | En continu (chaque changement de prix/stock) | Presque jamais (seulement ajout/retrait de produit ou changement structurel) |
| **Fichier qui la construit** | `init_source_db.py` | `build_vector_index.py` |

**Au moment d'une requête** : ChromaDB donne des `product_id` pertinents →
un seul lookup SQL groupé (`WHERE product_id IN (...)`) récupère les données
**100 % à jour** → le texte envoyé au LLM est reconstruit à la volée avec les
valeurs actuelles. Le LLM ne voit donc jamais un prix périmé.

---

## 3. Rôle de chaque fichier

| Fichier | Rôle |
|---|---|
| `init_source_db.py` | Construit la base source SQLite à partir des JSON produits (`Data/`) |
| `embeddings.py` | Modèle d'embedding **multilingue** partagé (`paraphrase-multilingual-MiniLM-L12-v2`, local via fastembed). Partagé = garantie que l'indexation et la recherche utilisent le MÊME modèle |
| `build_vector_index.py` | Indexe dans ChromaDB le **texte stable** de chaque produit (jamais prix/stock). Indexation complète, incrémentale (`indexer_produit_unique`) et suppression |
| `rag_search.py` | Recherche **hybride** (nom + sémantique) → seuil de pertinence → lookup SQL live → filtres volatils (stock, budget, taille, couleur) → construction du texte de contexte (résumé ou complet) |
| `intent_router.py` | Classifie la question (LLM léger) + extrait les entités, avec **validation en code** de tout ce que le LLM retourne |
| `aggregate_queries.py` | Classements (meilleurs vendeurs, moins cher, mieux notés, comptages) — requêtes sur la base source, PAS de recherche vectorielle |
| `faq_data.py` | Politiques de la boutique (commande, livraison, retours, codes promo), écrites par l'équipe, servies telles quelles |
| `orchestrator.py` | Chef d'orchestre : routeur → bonne source de données → génération → vérification → mémoire de session |
| `test_questions.py` | Test de couverture : envoie les 7 catégories de questions et écrit `resultats_tests_questions.txt` |

---

## 4. Le routeur d'intention (étape 1 de chaque question)

Fichier : `intent_router.py`

Un LLM **léger** (`llama-3.1-8b-instant` — la classification est une tâche
simple, inutile de dépenser le quota du gros modèle) reçoit la question et
l'historique récent, et retourne un JSON **volontairement minimal** :

```json
{
  "categorie": "RECHERCHE_PRODUIT",
  "produit_reference_contextuelle": false,
  "entites": {
    "produit_mentionne": "robe d'été",
    "categorie_produit": "Vêtement",
    "budget_max": 200
  }
}
```

**Pourquoi si peu de champs ?** Un prompt surchargé (11 champs, 60 sous-thèmes
FAQ) faisait oublier des champs au petit modèle de façon aléatoire. Tout ce
qui peut être déduit par du code déterministe l'est :

- **type de classement** ("le moins cher", "le minimum des prix") → mots-clés en code
- **en stock uniquement** ("disponible", "en stock") → regex en code
- **alternatives / "ce produit"** → regex `_reference_explicite` en code
- **sous-thème FAQ** → **cascade** : un 2ᵉ appel LLM ultra-léger, déclenché
  UNIQUEMENT pour les questions FAQ, avec seulement les ~10 clés de LA
  catégorie concernée (au lieu de 60 dans le prompt principal)
- **taille / couleur** → plus extraites du tout : les variantes (avec leur
  stock) figurent dans la fiche envoyée au LLM de réponse, qui lit lui-même
  "pas de taille M, couleurs disponibles : Blanc, Beige, Bleu"

### Les garde-fous en code (essentiels !)

Un petit LLM **se trompe et invente** — on ne lui fait jamais confiance
aveuglément. Chaque sortie passe par une validation :

| Garde-fou | Problème constaté en test | Solution |
|---|---|---|
| Catégorie ∈ liste connue | catégorie inventée → routage au hasard | repli sur `AUTRE` |
| JSON parsable + retries API | erreur 429 → chatbot qui crashe ou dit "pas compris" | retries avec backoff, modèle de secours, catégorie `ERREUR_TECHNIQUE` |
| **Ancrage du budget** | "robe pas chère" → le LLM inventait `budget_max=100` → 0 résultat | budget gardé seulement si la question contient un chiffre |
| **Ancrage du produit** | "Il coûte combien ?" → le LLM recopiait le produit de l'historique | `produit_mentionne` gardé seulement si nommé dans la question courante |
| Démonstratifs rejetés | `produit_mentionne: "ce produit"` → LIKE '%ce%' matchait la moitié du catalogue | "ce produit"/"cet article" ne sont jamais des noms de produit |
| Intention d'achat | "je veux acheter un téléphone" classé FAQ → "pas d'infos produits" | regex "je cherche / je veux acheter" force RECHERCHE_PRODUIT |
| Superlatifs | "le minimum des prix" classé AUTRE | détection mots-clés force CLASSEMENT_PRODUIT (sauf référence contextuelle) |
| Budget seul | "j'ai un budget 200dt" → réponse inutile sur le prix du produit en cours | rerouté en recherche de produits similaires sous ce budget |
| Références "ce produit" | le LLM oublie parfois le flag contextuel | détection regex de secours dans l'orchestrateur |
| Terme produit | le LLM oublie parfois `produit_mentionne` | extraction de secours depuis la question ("je cherche une veste en jean" → "veste en jean") |
| Vérification des prix cités | prix inventé en "DT" non détecté | tout montant TND/DT/dinars de la réponse doit exister dans le contexte |

---

## 5. Un exemple pas à pas pour CHAQUE type de question

### 5.1 SALUTATION — « Bonjour ! »

```
1. Routeur → categorie = SALUTATION
2. Orchestrateur → réponse FIXE, aucun retrieval, aucun LLM de génération
   (avant : "bonjour" partait en recherche vectorielle et répondait
    avec des produits aléatoires !)
```
**Réponse réelle :**
> Bonjour ! Je suis l'assistant de la boutique. Je peux t'aider à trouver un
> produit, vérifier un prix, un stock, une promotion... Que cherches-tu ?

---

### 5.2 RECHERCHE_PRODUIT — « Je cherche une robe d'été pas chère »

```
1. Routeur (8b) → categorie = RECHERCHE_PRODUIT
   entites = { produit_mentionne: "robe d'été", categorie_produit: "Vêtement" }
   ⚠ garde-fous : un budget inventé serait rejeté (pas de chiffre dans la
     question) ; si le routeur se trompe de catégorie, la regex "je cherche"
     force RECHERCHE_PRODUIT

2. rag_search.rechercher(question, nom_produit="robe", category="Vêtement",
                         mode_contexte="resume")
   a. embeddings.embed_query("Je cherche une robe d'été pas chère") → vecteur
   b. ChromaDB → top 15 product_id + distances
   c. SEUIL de pertinence : distance ≤ 0.58 sinon écarté
   d. FUSION HYBRIDE : rechercher_par_nom("robe") en SQL → les produits dont
      le NOM contient "robe" passent en tête (ordonnés par pertinence vecteur)
   e. Lookup SQL groupé → données 100 % fraîches (prix, stock du moment)
   f. Filtres volatils (ici aucun) + produits EN STOCK priorisés
   g. construire_texte_resume() pour chaque produit retenu :
      nom, prix (avec promo), dispo, 2-3 atouts, note — PAS la fiche complète

3. Contexte = liste résumée + consigne "présente brièvement, 1-2 lignes par
   produit, ne jamais dire qu'aucun autre produit n'existe"

4. Génération LLM (température 0) → vérification des prix cités → réponse

5. Session : mémorise les produits montrés (le 1er devient "dernier produit
   discuté")
```
**Réponse réelle :**
> Voici les options disponibles :
> - Robe d'été fleurie (Modia) — ID VET_100011 : 32,85 TND, en stock, note 4,3/5...
> - Robe d'été fleurie (Lumea) — ID VET_100089 : 97,99 TND, en stock, note 4,0/5...
>
> Si vous souhaitez en savoir plus sur l'une de ces options...

**Pourquoi la recherche hybride ?** Test réel : pour « veste en jean »,
l'embedding classait des pantalons chinos (distance 0.449) DEVANT les vraies
vestes en jean (0.455) — distances quasi identiques, le vectoriel seul
discrimine mal les noms. Avec la fusion par nom, les 4 vestes en jean
remontent en tête.

---

### 5.3 INFO_PRODUIT (contextuel) — « Ce vêtement est en quelle matière ? »

*(posée juste après une recherche de jean)*

```
1. Routeur → categorie = INFO_PRODUIT, produit_reference_contextuelle = true
   (+ détection regex de secours si le LLM oublie le flag)
2. Orchestrateur : session.dernier_produit_id = "VET_100126" (le jean
   discuté au tour précédent)
   → rag_search.recuperer_produits_frais(["VET_100126"])  (lookup SQL direct)
   → construire_texte_contexte() : fiche COMPLÈTE (matière, entretien,
     variantes, prix, stock, avis, livraison, retours)
3. Génération LLM sur cette fiche → réponse précise
```
**Réponse réelle :**
> Le vêtement "Jean slim (Trendix)" est en matière de 80% coton et 20% polyester.

**Cas limite géré** : si le client dit « ce produit » alors qu'aucun produit
n'a été discuté, le chatbot **demande une clarification** au lieu de deviner :
> De quel produit parles-tu exactement ? Donne-moi son nom...

---

### 5.4 STOCK_PRODUIT — « Ce produit est-il en stock ? »

```
Même chemin que 5.3 : lookup SQL direct du dernier produit discuté.
Le stock lu est celui de LA SECONDE MÊME (jamais une valeur pré-calculée).
```
**Réponse réelle :**
> Oui, le pantalon chino Uwear est en stock. Il y a 28 unités disponibles.

Et pour une question sans donnée disponible (« Quand sera-t-il de nouveau
disponible ? ») le chatbot **avoue** :
> Je n'ai pas d'information sur la date de réapprovisionnement...

---

### 5.5 PRIX_PRODUIT — « Y a-t-il une réduction sur ce produit ? »

```
1. Routeur → PRIX_PRODUIT + référence contextuelle
2. Lookup SQL direct → prix ACTUEL, et le prix promo n'est utilisé QUE si
   promo_active = true (un prix promo résiduel d'une promo terminée est ignoré)
3. Génération + VÉRIFICATION : chaque montant "X TND" de la réponse doit
   exister dans le contexte, sinon une régénération est forcée
```
**Réponse réelle :**
> Oui, il y a une réduction sur le débardeur basique Vestra (VET_100359).
> Le prix normal est de 41,47 TND, mais il est actuellement en promotion à
> 35,25 TND, soit une réduction de 15% jusqu'au 2026-07-28.

---

### 5.6 CLASSEMENT_PRODUIT — « Quel est le prix le plus bas pour cette catégorie ? »

**Aucune recherche vectorielle** (un classement n'a pas de sens sémantique)
et **aucun LLM** (constaté en test : le LLM citait parfois le produit n°2
comme « le moins cher »).

```
1. Routeur → CLASSEMENT_PRODUIT, type_classement = prix_croissant
   (repli mots-clés si le LLM l'oublie : "moins cher" → prix_croissant)
2. "cette catégorie" → celle du dernier produit discuté (pas un rayon codé
   en dur)
3. aggregate_queries.prix_le_plus_bas(categorie, 5) : requête SQL + tri EN
   CODE sur le prix effectif (promo active uniquement)
4. La réponse est CONSTRUITE PAR LE CODE : liste numérotée exacte,
   le n°1 est mathématiquement le moins cher. Zéro hallucination possible.
```
**Réponse réelle :**
> Voici les prix les plus bas en Vêtement, du moins cher au plus cher :
> 1. Pull en laine uni (Modia) — ID VET_100064 : ... 15.06 TND (promo -30%...)
> 2. Legging sport (Zalyn) — ID VET_100162 : ... 16.27 TND (promo -30%...)
> ...

Autres classements disponibles : `meilleurs_vendeurs` (popularité = volume
d'avis pondéré par la note, faute de données de ventes dans le jeu de démo —
en production : trier sur `sales_30d`), `mieux_notes` (minimum 10 avis),
`prix_le_plus_eleve`, `compter_produits`.

---

### 5.7 Alternatives — « Montrez-moi des alternatives moins chères à ce produit »

```
1. Détection (flag routeur OU regex "alternatives") + dernier produit connu
2. La requête vectorielle N'est PAS la phrase du client (embedder
   "alternatives moins chères" ne veut rien dire) : c'est le NOM +
   DESCRIPTION du produit de référence → produits similaires
3. Plafond de prix = prix effectif du produit de référence
4. Le produit de référence est exclu des résultats
5. REPLI si aucun similaire moins cher : re-recherche sans plafond +
   aveu honnête
```
**Réponse réelle (le produit était déjà l'un des moins chers) :**
> Désolé, mais il n'y a pas d'alternatives moins chères à la "Robe d'été
> fleurie (Modia)" à 32.85 TND. En effet, ce produit est déjà l'un des moins
> chers de sa catégorie. Cependant, voici quelques produits similaires qui
> sont plus chers : ...

---

### 5.8 FAQ — « Quels moyens de paiement acceptez-vous ? »

```
1. Routeur → FAQ_COMMANDE, sous_theme_faq = "moyens_paiement"
2. Le texte de la politique est servi MOT POUR MOT depuis faq_data.py —
   AUCUN LLM. Une reformulation pourrait déformer une politique
   ("délai variable" qui devient "14 jours").
3. Si le sous-thème n'est pas identifié : toutes les politiques de la
   catégorie sont passées au LLM avec consigne "cite textuellement".
```
**Réponse réelle (texte exact de `faq_data.py`) :**
> Carte bancaire, paiement à la livraison, et paiement en plusieurs fois
> (3x ou 4x sans frais) selon les produits.

⚠️ Les textes de `faq_data.py` sont des **exemples de structure** — à
remplacer par les vraies politiques de la boutique avant mise en production.

---

### 5.9 HORS PÉRIMÈTRE — « Où est mon colis ? » / « Pourquoi le prix a changé ? »

Certaines questions n'ont **structurellement aucune donnée** dans le système
(pas de système de tracking connecté, pas d'historique de prix stocké).
Plutôt que de laisser le LLM inventer un statut de livraison :

```
1. Routeur → SUIVI_COLIS (ou HISTORIQUE_PRIX)
2. Réponse honnête PRÉ-ÉCRITE, aucun appel LLM
```
**Réponse réelle :**
> Je n'ai pas accès au suivi de commande depuis cette conversation. Merci de
> consulter la section 'Mes commandes' de ton compte, ou de contacter le
> support avec ton numéro de commande.

---

### 5.10 ERREUR_TECHNIQUE — panne ou quota API épuisé

Si l'API Groq est réellement indisponible malgré les retries et le modèle de
secours, le chatbot le dit honnêtement (avant, il répondait faussement
« je n'ai pas compris ta demande ») :
> Je rencontre un problème technique momentané (service saturé).
> Merci de réessayer dans quelques minutes.

---

## 6. La mémoire de session (multi-tours)

Classe `SessionMemoire` dans `orchestrator.py` — un objet par conversation :

| Ce qu'elle retient | À quoi ça sert |
|---|---|
| Les 10 derniers échanges | contexte donné au routeur pour comprendre "il", "ce produit" |
| `dernier_produit_id` | résoudre "il coûte combien ?" sans redemander le nom |
| `derniers_resultats_ids` | savoir quelle liste a été montrée au client |

**Subtilité importante (bug corrigé en test)** : après chaque réponse,
`caler_sur_reponse()` aligne le produit mémorisé sur celui que la réponse
**mentionne réellement** — pas sur le 1er résultat du retrieval. Sinon :
le bot parle du Jean slim, mémorise le Débardeur (top-1 de la recherche), et
« il coûte combien ? » répond sur le mauvais produit.

Usage :
```python
session = orchestrator.SessionMemoire()   # une par client
reponse1 = orchestrator.repondre("Je cherche un jean", session)
reponse2 = orchestrator.repondre("Il coûte combien ?", session)  # résolu !
```

---

## 7. Les couches anti-hallucination (récapitulatif)

1. **Routage** : chaque type de question va vers SA source de données — rien
   ne passe "par défaut" dans la recherche vectorielle.
2. **Seuil de pertinence** (distance ≤ 0.58, calibré empiriquement) : une
   question hors catalogue (« vendez-vous des voitures ? ») retourne
   0 produit au lieu de 15 produits hors sujet présentés comme des faits.
3. **Données toujours fraîches** : lookup SQL au moment de la question,
   prix promo utilisé seulement si `promo_active = true`.
4. **Contexte adapté à l'intention** : résumé pour la découverte (sinon le
   LLM récite la fiche technique), complet pour les questions produit.
5. **Prompt strict + température 0** à la génération.
6. **Vérification post-génération des prix** : tout montant cité doit exister
   dans le contexte, sinon régénération forcée.
7. **Réponses sans LLM** partout où c'est possible : FAQ (mot pour mot),
   classements (construits par le code), hors périmètre et salutations
   (pré-écrites).
8. **Aveux honnêtes** : info absente → « je n'ai pas cette information »,
   référence ambiguë → demande de clarification, panne → message technique.

---

## 8. Choix techniques (et pourquoi)

| Choix | Raison |
|---|---|
| Embedding `paraphrase-multilingual-MiniLM-L12-v2` (local, fastembed/ONNX) | Le défaut de ChromaDB est anglophone → pertinence médiocre en français. Modèle multilingue, léger, sans PyTorch ni GPU. Groq n'offre pas d'API d'embeddings. |
| Routeur sur `llama-3.1-8b-instant` | Classification = tâche simple ; chaque modèle Groq a son propre quota → le routage ne vide plus le quota du modèle de génération |
| Génération sur `llama-3.3-70b-versatile` + secours 8b | Qualité de rédaction ; bascule automatique si quota épuisé (quota journalier détecté → bascule immédiate, limite par minute → retries avec backoff) |
| SQLite en prototype | À migrer vers PostgreSQL/MySQL pour les 120 000 produits réels |
| Tri des agrégats en Python | OK pour 1 100 produits de démo ; en production : colonnes SQL indexées (`sales_30d`, `unit_price`) et `ORDER BY` natif |

---

## 9. Comment lancer le projet

```bash
# 1. Dépendances
py -m pip install -r requirements.txt        # chromadb, groq, python-dotenv, fastembed

# 2. Clé API dans .env
GROQ_API_KEY=...

# 3. Construire la base source (une fois, ou après changement des JSON)
py init_source_db.py

# 4. Indexer ChromaDB (une fois, ou après ajout/retrait de produits,
#    ou si le modèle d'embedding change)
py build_vector_index.py

# 5. Démo conversationnelle
py orchestrator.py

# 6. Test de couverture des 7 types de questions
py test_questions.py                         # → resultats_tests_questions.txt
```

---

## 10. Ce qui reste à faire pour la production

1. Appliquer l'enrichissement aux **120 000 lignes** du CSV réel
   (`update_data.py`), en dérivant les attributs des colonnes existantes.
2. Trier les classements sur les **vraies colonnes de ventes**
   (`sales_7d/30d/90d`) au lieu du proxy "volume d'avis".
3. Remplacer les textes de `faq_data.py` par les **vraies politiques**.
4. Migrer SQLite → **PostgreSQL/MySQL** (et les agrégats en SQL natif).
5. Connecter un vrai système de **suivi de commande** (catégorie SUIVI_COLIS).
6. Construire un **jeu d'évaluation** annoté (~100 questions, catégorie et
   réponse attendues) pour mesurer chaque amélioration au lieu de tester à la
   main.
7. Passer au **tier payant Groq** (le quota gratuit de 100k tokens/jour du
   70b est vite consommé) — ou héberger le modèle.
