import Constants from 'expo-constants';

// —— Configuration de l'API ————————————————————————————————————————
// Par défaut, l'app détecte automatiquement l'adresse IP du PC qui lance
// Expo (le backend Spring Boot doit tourner sur ce même PC, port 8089).
// Pour forcer une adresse manuellement, remplacez null par exemple par :
//   const MANUAL_API_URL = 'http://192.168.1.20:8089';
const MANUAL_API_URL = null;

function resolveBaseUrl() {
  if (MANUAL_API_URL) return MANUAL_API_URL;
  // hostUri ressemble à "192.168.1.12:8081" quand on lance via Expo Go
  const hostUri = Constants.expoConfig?.hostUri;
  const host = hostUri ? hostUri.split(':')[0] : 'localhost';
  return `http://${host}:8089`;
}

export const API_BASE = resolveBaseUrl();

// API ML FastAPI (uvicorn). Ajustez le port si vous lancez uvicorn ailleurs
// (ex. `uvicorn app.main:app --port 8001` → 8001).
const ML_API_PORT = 8001;
export const ML_API_BASE = API_BASE.replace(':8089', `:${ML_API_PORT}`);

// Timeout court (2,5 s) pour basculer vite en mode démo si l'API ne répond pas
async function request(path, options = {}, timeoutMs = 2500) {
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), timeoutMs);
  try {
    const res = await fetch(`${API_BASE}${path}`, {
      headers: { 'Content-Type': 'application/json' },
      signal: ctl.signal,
      ...options,
    });
    clearTimeout(timer);
    if (!res.ok) {
      const err = new Error(`HTTP ${res.status}`);
      err.status = res.status;
      throw err;
    }
    const text = await res.text();
    return text ? JSON.parse(text) : null;
  } catch (e) {
    clearTimeout(timer);
    throw e;
  }
}

// Mêmes endpoints que le frontend web (Spring Boot :8089)
export const api = {
  getProducts: () => request('/api/products'),
  addProduct: (p) => request('/api/products', { method: 'POST', body: JSON.stringify(p) }),
  deleteProduct: (id) => request(`/api/products/${id}`, { method: 'DELETE' }),

  getPredictions: () => request('/api/predictions'),
  runPredictions: () => request('/api/predictions/run', { method: 'POST' }, 30000),

  getClients: () => request('/api/clients'),
  addClient: (c) => request('/api/clients', { method: 'POST', body: JSON.stringify(c) }),
  deleteClient: (id) => request(`/api/clients/${id}`, { method: 'DELETE' }),

  // Tentative de connexion ; si l'API n'expose pas /api/auth/login,
  // l'écran Login bascule en « mode démo » (comme la maquette).
  login: (email, password, role) =>
    request('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password, role }),
    }),
};

// —— API ML (FastAPI) : file de validation du LLM scraper ——————————
async function mlRequest(path, options = {}, timeoutMs = 4000) {
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), timeoutMs);
  try {
    const res = await fetch(`${ML_API_BASE}${path}`, {
      headers: { 'Content-Type': 'application/json' },
      signal: ctl.signal,
      ...options,
    });
    clearTimeout(timer);
    if (!res.ok) {
      const err = new Error(`HTTP ${res.status}`);
      err.status = res.status;
      throw err;
    }
    const text = await res.text();
    return text ? JSON.parse(text) : null;
  } catch (e) {
    clearTimeout(timer);
    throw e;
  }
}

export const mlApi = {
  getValidations: () => mlRequest('/api/v1/validations'),

  // Analyse d'une photo de produit par le modèle vision (Groq) : renvoie
  // { isProduct, fields: {name, categoryEnc, seasonEnc, unitPrice}, missing }.
  // Timeout long : upload de l'image + inférence LLM.
  extractProductFromImage: (imageBase64, mimeType = 'image/jpeg') =>
    mlRequest(
      '/api/v1/products/extract-from-image',
      {
        method: 'POST',
        body: JSON.stringify({ image_base64: imageBase64, mime_type: mimeType }),
      },
      90000
    ),
  approveValidation: (id) =>
    mlRequest(`/api/v1/validations/${encodeURIComponent(id)}/approve`, { method: 'POST' }, 15000),
  ignoreValidation: (id) =>
    mlRequest(`/api/v1/validations/${encodeURIComponent(id)}/ignore`, { method: 'POST' }),
};
