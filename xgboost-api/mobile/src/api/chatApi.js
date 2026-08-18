import AsyncStorage from '@react-native-async-storage/async-storage';
import Constants from 'expo-constants';

// —— API Chatbot RAG (dossier RAG, uvicorn api:app --host 0.0.0.0 --port 8000)
// Le client est sans état : il n'envoie que session_id + message ; toute la
// mémoire de conversation vit côté serveur (cf. DOCUMENTATION_API.pdf).
const RAG_PORT = 8000;

function resolveBaseUrl() {
  const hostUri = Constants.expoConfig?.hostUri;
  const host = hostUri ? hostUri.split(':')[0] : 'localhost';
  return `http://${host}:${RAG_PORT}`;
}

export const CHAT_API_BASE = resolveBaseUrl();

const CLE_SESSION = 'chat_session_id';
const TIMEOUT_MS = 120000; // l'agent peut enchaîner 2-3 appels LLM (3-20 s/message)

async function fetchAvecTimeout(url, options = {}) {
  const ctrl = new AbortController();
  const t = setTimeout(() => ctrl.abort(), TIMEOUT_MS);
  try {
    return await fetch(url, { ...options, signal: ctrl.signal });
  } finally {
    clearTimeout(t);
  }
}

// Envoie un message ; crée la session au 1er appel et la persiste.
export async function envoyerMessage(message) {
  const sessionId = await AsyncStorage.getItem(CLE_SESSION);
  const res = await fetchAvecTimeout(`${CHAT_API_BASE}/api/v1/chat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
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

// Recharge la conversation (retour au premier plan / réouverture du chat).
export async function chargerHistorique() {
  const sessionId = await AsyncStorage.getItem(CLE_SESSION);
  if (!sessionId) return [];
  const res = await fetchAvecTimeout(`${CHAT_API_BASE}/api/v1/chat/${sessionId}/historique`);
  if (res.status === 404) {
    // session expirée (purge après 1 h) : repartir proprement
    await AsyncStorage.removeItem(CLE_SESSION);
    return [];
  }
  if (!res.ok) throw new Error(`Erreur ${res.status}`);
  return (await res.json()).echanges || [];
}

// Bouton « nouvelle conversation ».
export async function nouvelleConversation() {
  const sessionId = await AsyncStorage.getItem(CLE_SESSION);
  if (sessionId) {
    await fetchAvecTimeout(`${CHAT_API_BASE}/api/v1/chat/${sessionId}`, {
      method: 'DELETE',
    }).catch(() => {});
    await AsyncStorage.removeItem(CLE_SESSION);
  }
}
