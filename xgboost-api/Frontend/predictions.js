const API = 'http://localhost:8089';
let allPreds = [];

const LABELS = { 
  HIGH_SALES_GROWTH: 'Forte croissance', 
  INCREASE_STOCK: 'Réapprovisionner', 
  PUT_ON_PROMOTION: 'Promotion' 
};

const BADGE = { 
  HIGH_SALES_GROWTH: 'badge-growth', 
  INCREASE_STOCK: 'badge-stock', 
  PUT_ON_PROMOTION: 'badge-promo' 
};

const COLORS = { 
  HIGH_SALES_GROWTH: '#1D9E75', 
  INCREASE_STOCK: '#185FA5', 
  PUT_ON_PROMOTION: '#993C1D' 
};

// États visuels (squelette / vide / erreur)
const SKELETON_CARDS = Array.from({ length: 6 }, () =>
  '<div class="pred-card sk-card"><div class="skeleton" style="width:60%;height:16px"></div><div class="skeleton" style="width:100%;height:6px;margin:16px 0"></div><div class="skeleton" style="width:90%"></div><div class="skeleton" style="width:40%;margin-top:8px"></div></div>'
).join('');

const ICON_OFFLINE = '<svg class="state-icon" viewBox="0 0 24 24"><line x1="1" y1="1" x2="23" y2="23"/><path d="M16.72 11.06A10.94 10.94 0 0 1 19 12.55"/><path d="M5 12.55a10.94 10.94 0 0 1 5.17-2.39"/><path d="M10.71 5.05A16 16 0 0 1 22.58 9"/><path d="M1.42 9a15.91 15.91 0 0 1 4.7-2.88"/><path d="M8.53 16.11a6 6 0 0 1 6.95 0"/><line x1="12" y1="20" x2="12.01" y2="20"/></svg>';

const ICON_INBOX = '<svg class="state-icon" viewBox="0 0 24 24"><polyline points="22 12 16 12 14 15 10 15 8 12 2 12"/><path d="M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z"/></svg>';

// Chargement des prédictions
async function loadPredictions() {
  document.getElementById('cards-grid').innerHTML = SKELETON_CARDS;
  try {
    const data = await fetch(`${API}/api/predictions`).then(r => r.json());
    allPreds = data;
    
    document.getElementById('m-growth').textContent = data.filter(p => p.decision === 'HIGH_SALES_GROWTH').length;
    document.getElementById('m-stock').textContent = data.filter(p => p.decision === 'INCREASE_STOCK').length;
    document.getElementById('m-promo').textContent = data.filter(p => p.decision === 'PUT_ON_PROMOTION').length;
    
    renderCards(data);
  } catch(e) {
    document.getElementById('cards-grid').innerHTML = `<div style="grid-column:1/-1"><div class="state state-error">${ICON_OFFLINE}<div class="state-title">API indisponible</div><div class="state-text">Impossible de contacter le serveur Spring Boot sur <code>localhost:8089</code>.<br>Démarrez le backend puis réessayez.</div><button class="btn btn-outline" onclick="loadPredictions()">Réessayer</button></div></div>`;
    console.error('Erreur de chargement:', e);
  }
}

// Rendu des cartes
function renderCards(data) {
  const grid = document.getElementById('cards-grid');
  
  if (!data.length) {
    grid.innerHTML = `<div style="grid-column:1/-1"><div class="state">${ICON_INBOX}<div class="state-title">Aucune recommandation</div><div class="state-text">Le modèle n'a encore rien analysé pour ce filtre.<br>Cliquez sur « Lancer les prédictions » pour générer des recommandations.</div></div></div>`;
    return;
  }
  
  grid.innerHTML = data.map(p => {
    const conf = Math.round(p.confiance * 100);
    const date = p.predictedAt ? new Date(p.predictedAt).toLocaleDateString('fr-FR', {
      day: '2-digit',
      month: 'short',
      year: 'numeric'
    }) : '—';
    
    return `
      <div class="pred-card">
        <div class="pred-card-header">
          <div class="pred-product-name"><span class="dot" style="background:${COLORS[p.decision] || 'var(--accent)'}"></span>${escapeHtml(p.productName) || 'Produit'}</div>
          <span class="badge ${BADGE[p.decision] || ''}">${LABELS[p.decision] || p.decision}</span>
        </div>
        <div class="pred-conf">
          <span class="conf-label">Confiance</span>
          <div class="conf-bar">
            <div class="conf-fill" style="width:${conf}%;background:${COLORS[p.decision]}"></div>
          </div>
          <span class="conf-value">${conf}%</span>
        </div>
        <div class="pred-rec">${escapeHtml(p.recommandation) || '—'}</div>
        <div class="pred-date">Prédit le ${date}</div>
      </div>
    `;
  }).join('');
}

// Filtrage des cartes
function filter(decision, btn) {
  document.querySelectorAll('.filter-btn').forEach(b => b.classList.remove('active'));
  btn.classList.add('active');
  
  const filtered = decision === 'all' 
    ? allPreds 
    : allPreds.filter(p => p.decision === decision);
  
  renderCards(filtered);
}

// Lancement des prédictions
async function runPredictions() {
  const btn = document.getElementById('btn-run');
  btn.disabled = true;
  btn.innerHTML = '<span class="spinner"></span> Analyse en cours...';
  
  try {
    const response = await fetch(`${API}/api/predictions/run`, { method: 'POST' });
    
    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`);
    }
    
    showToast('Prédictions lancées avec succès !');
    await loadPredictions();
  } catch(e) {
    showToast('Erreur lors du lancement des prédictions');
    console.error('Erreur:', e);
  }
  
  btn.disabled = false;
  btn.innerHTML = '<svg class="icon" width="13" height="13" viewBox="0 0 24 24" aria-hidden="true"><polygon points="5 3 19 12 5 21 5 3"/></svg> Lancer les prédictions';
}

// Affichage des notifications
function showToast(msg) {
  const t = document.getElementById('toast');
  t.textContent = msg;
  t.classList.add('show');
  setTimeout(() => t.classList.remove('show'), 3000);
}

// Utilitaires
function escapeHtml(str) {
  if (!str) return str;
  return str
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

// Gestion du sidebar responsive
function toggleSidebar() {
  document.getElementById('sidebar').classList.toggle('open');
  document.getElementById('overlay').classList.toggle('show');
}

function closeSidebar() {
  document.getElementById('sidebar').classList.remove('open');
  document.getElementById('overlay').classList.remove('show');
}

// Initialisation
loadPredictions();