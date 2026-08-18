# API Chatbot RAG E-commerce — Documentation

> API REST (FastAPI) exposant le chatbot vendeur pour l'application mobile
> React Native. Fichier : `api.py`. Version 1.0.

---

## 1. Vue d'ensemble

```
App React Native                    Serveur (dossier RAG)
┌──────────────┐   HTTP/JSON   ┌─────────────────────────────────┐
│  écran chat   │ ───────────▶ │  api.py (FastAPI)               │
│  session_id   │ ◀─────────── │    │ registre de sessions       │
│ (AsyncStorage)│              │    ▼                            │
└──────────────┘              │  agent.py (tool calling, Qwen)  │
                              │    │ outils                     │
                              │    ▼                            │
                              │  ChromaDB + produits_source.db  │
                              │  + faq_data + Groq API          │
                              └─────────────────────────────────┘
```

- **Le client mobile est sans état** : il n'envoie que son `session_id` et le
  message. Toute la mémoire de conversation (historique, produit en
  discussion, produits déjà proposés) vit côté serveur.
- **Deux pipelines** sont exposés : `agent` (défaut — tool calling avec
  historique) et `routeur` (ancien pipeline par catégories, gardé pour
  comparaison pendant la migration).

## 2. Démarrage du serveur

**Prérequis** : Python 3.13, dépendances installées (`py -m pip install -r
requirements.txt`), clé `GROQ_API_KEY` dans le fichier `.env` du dossier RAG,
bases construites (`init_source_db.py` puis `build_vector_index.py`).

```powershell
cd C:\Users\lenovo\OneDrive\Desktop\RAG
py -m uvicorn api:app --host 0.0.0.0 --port 8000
```

- `--host 0.0.0.0` : indispensable pour qu'un téléphone sur le même réseau
  puisse joindre le PC.
- Documentation interactive auto-générée : `http://localhost:8000/docs`
  (Swagger) et `/redoc`.
- **Important : lancer depuis le dossier RAG** (le `.env` et les bases sont
  résolus relativement à ce dossier).

## 3. Concepts

### Session
Une session = une conversation. Créée par le serveur au premier message
(champ `session_id` absent), identifiée par un jeton hexadécimal à renvoyer
à chaque message suivant.

- **Expiration** : purge après **1 heure d'inactivité**.
- **Session inconnue ou expirée** envoyée par le client → le serveur repart
  silencieusement sur une conversation vide avec ce même identifiant
  (l'app ne casse jamais, elle perd juste le contexte).
- **Concurrence** : un verrou par session sérialise les messages d'un même
  client ; deux sessions différentes sont traitées en parallèle.

### Pipeline
- `agent` *(défaut)* : le LLM choisit ses outils (recherche hybride, fiche
  produit, classements, suggestions cadeau, produits similaires, FAQ, SQL
  lecture seule) et reçoit l'historique complet de la conversation.
- `routeur` : l'ancien pipeline à catégories + garde-fous. À ne pas utiliser
  dans l'app — il existe pour les comparaisons pendant la migration.

---

## 4. Référence des endpoints

Base : `http://<ip-du-serveur>:8000`

### 4.1 `POST /api/v1/chat` — envoyer un message

**Corps (JSON)**

| Champ | Type | Obligatoire | Description |
|---|---|---|---|
| `message` | string | oui | Le message du client (non vide) |
| `session_id` | string | non | Absent au 1er message ; obligatoire ensuite pour garder le contexte |
| `pipeline` | string | non | `"agent"` (défaut) ou `"routeur"` |

**Réponse `200`**

```json
{
  "session_id": "25bc6aa369574898bb3cf50f6d01560d",
  "reponse": "Voici les résultats pour un jean en coton adapté à l'hiver : ..."
}
```

**Erreurs** : `400` message vide ou pipeline invalide · `422` corps JSON
malformé (validation Pydantic) · `502` échec du chatbot (détail dans
`detail`).

**Exemple curl**

```bash
curl -X POST http://localhost:8000/api/v1/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "je cherche un jean en coton pour l'\''hiver"}'
```

**Exemple JavaScript (fetch)**

```javascript
const res = await fetch(`${API}/api/v1/chat`, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ message, session_id: sessionId }),
});
const { session_id, reponse } = await res.json();
```

### 4.2 `GET /api/v1/chat/{session_id}/historique` — relire la conversation

Sert à réafficher la conversation quand l'app revient au premier plan.

**Réponse `200`**

```json
{
  "session_id": "25bc6aa3...",
  "echanges": [
    { "client": "je cherche un jean...", "assistant": "Voici les résultats..." },
    { "client": "il coûte combien ?",   "assistant": "Le premier jean coûte..." }
  ]
}
```

**Erreurs** : `404` session inconnue ou expirée (l'app doit alors repartir
sur une conversation vide et oublier son `session_id`).

### 4.3 `DELETE /api/v1/chat/{session_id}` — réinitialiser

Bouton "nouvelle conversation" de l'app. Toujours `200`, même si la session
n'existait plus :

```json
{ "session_id": "25bc6aa3...", "statut": "réinitialisée" }
```

### 4.4 `GET /health` — supervision

```json
{ "statut": "ok", "sessions_actives": 3 }
```

---

## 5. Cycle de vie côté app (séquence type)

```
App                                   API
 │ POST /chat {message}                │   1er message, sans session_id
 │────────────────────────────────────▶│
 │◀──────── {session_id: S, reponse} ──│   S stocké en AsyncStorage
 │ POST /chat {message, session_id: S} │   messages suivants
 │────────────────────────────────────▶│
 │◀──────────────────── {S, reponse} ──│   contexte résolu ("il", "ce produit")
 │ GET /chat/S/historique              │   retour au premier plan
 │ DELETE /chat/S                      │   bouton "nouvelle conversation"
```

## 6. Intégration React Native — module prêt à l'emploi

```javascript
// chatApi.js
import AsyncStorage from "@react-native-async-storage/async-storage";

// IP locale du PC (ipconfig -> IPv4). Émulateur Android : 10.0.2.2
const API = "http://192.168.1.10:8000";
const CLE_SESSION = "chat_session_id";
const TIMEOUT_MS = 120000; // l'agent peut enchaîner 2-3 appels LLM

async function fetchAvecTimeout(url, options = {}) {
  const ctrl = new AbortController();
  const t = setTimeout(() => ctrl.abort(), TIMEOUT_MS);
  try {
    return await fetch(url, { ...options, signal: ctrl.signal });
  } finally {
    clearTimeout(t);
  }
}

export async function envoyerMessage(message) {
  const sessionId = await AsyncStorage.getItem(CLE_SESSION);
  const res = await fetchAvecTimeout(`${API}/api/v1/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message, session_id: sessionId }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `Erreur ${res.status}`);
  }
  const data = await res.json();
  await AsyncStorage.setItem(CLE_SESSION, data.session_id);
  return data.reponse;
}

export async function chargerHistorique() {
  const sessionId = await AsyncStorage.getItem(CLE_SESSION);
  if (!sessionId) return [];
  const res = await fetchAvecTimeout(`${API}/api/v1/chat/${sessionId}/historique`);
  if (res.status === 404) {           // session expirée : repartir proprement
    await AsyncStorage.removeItem(CLE_SESSION);
    return [];
  }
  return (await res.json()).echanges;
}

export async function nouvelleConversation() {
  const sessionId = await AsyncStorage.getItem(CLE_SESSION);
  if (sessionId) {
    await fetchAvecTimeout(`${API}/api/v1/chat/${sessionId}`, { method: "DELETE" });
    await AsyncStorage.removeItem(CLE_SESSION);
  }
}
```

**Bonnes pratiques UI** : afficher un indicateur "en train d'écrire" pendant
l'attente ; désactiver l'envoi tant qu'une réponse est en cours (le serveur
sérialise de toute façon les messages d'une même session) ; sur erreur `502`,
proposer "réessayer".

## 7. Limites actuelles & mise en production

| Sujet | État actuel | Pour la production |
|---|---|---|
| Sessions | En mémoire du processus (1 worker uvicorn) | Redis ou base de données si plusieurs workers/instances |
| Authentification | Aucune | Jeton par utilisateur (JWT) + rate limiting |
| CORS | Ouvert (`*`) | Restreindre aux origines de l'app |
| Transport | HTTP | HTTPS derrière un reverse proxy (nginx/Caddy) |
| Quotas LLM | Tier gratuit Groq (bascule auto Qwen → Llama 70b, tracée dans les logs serveur) | Tier payant Groq |
| Latence | 3-20 s par message selon le nombre d'appels d'outils | Streaming des réponses (SSE) envisageable |

## 8. Test rapide sans l'app

```powershell
# Santé
Invoke-RestMethod http://localhost:8000/health

# Conversation de deux messages
$r1 = Invoke-RestMethod -Uri http://localhost:8000/api/v1/chat -Method Post `
  -ContentType "application/json; charset=utf-8" `
  -Body (@{ message = "je cherche un jean" } | ConvertTo-Json)
$r1.reponse

$r2 = Invoke-RestMethod -Uri http://localhost:8000/api/v1/chat -Method Post `
  -ContentType "application/json; charset=utf-8" `
  -Body (@{ message = "il coûte combien ?"; session_id = $r1.session_id } | ConvertTo-Json)
$r2.reponse
```

*(Note : si la console PowerShell affiche `Ã©` au lieu de `é`, c'est un
artefact d'affichage de la console — l'API renvoie de l'UTF-8 correct.)*
