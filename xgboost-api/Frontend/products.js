const API = 'http://localhost:8089';
let products = [];

// États visuels (squelette / vide / erreur)
const SKELETON_ROWS = Array.from({ length: 4 }, () =>
  `<tr class="sk-row">${'<td><div class="skeleton"></div></td>'.repeat(9)}</tr>`
).join('');

const ICON_OFFLINE = '<svg class="state-icon" viewBox="0 0 24 24"><line x1="1" y1="1" x2="23" y2="23"/><path d="M16.72 11.06A10.94 10.94 0 0 1 19 12.55"/><path d="M5 12.55a10.94 10.94 0 0 1 5.17-2.39"/><path d="M10.71 5.05A16 16 0 0 1 22.58 9"/><path d="M1.42 9a15.91 15.91 0 0 1 4.7-2.88"/><path d="M8.53 16.11a6 6 0 0 1 6.95 0"/><line x1="12" y1="20" x2="12.01" y2="20"/></svg>';

const ICON_INBOX = '<svg class="state-icon" viewBox="0 0 24 24"><polyline points="22 12 16 12 14 15 10 15 8 12 2 12"/><path d="M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z"/></svg>';

const ICON_STAR = '<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/></svg>';

const ICON_TRASH = '<svg class="icon" width="14" height="14" viewBox="0 0 24 24" aria-hidden="true"><polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/><line x1="10" y1="11" x2="10" y2="17"/><line x1="14" y1="11" x2="14" y2="17"/></svg>';

// Chargement des produits
async function loadProducts() {
  document.getElementById('tbody').innerHTML = SKELETON_ROWS;
  try {
    const data = await fetch(`${API}/api/products`).then(r => r.json());
    products = data;
    document.getElementById('count').textContent = data.length;
    renderTable(data);
  } catch(e) {
    document.getElementById('tbody').innerHTML = `<tr><td colspan="9"><div class="state state-error">${ICON_OFFLINE}<div class="state-title">API indisponible</div><div class="state-text">Impossible de contacter le serveur Spring Boot sur <code>localhost:8089</code>.<br>Démarrez le backend puis réessayez.</div><button class="btn btn-outline" onclick="loadProducts()">Réessayer</button></div></td></tr>`;
    console.error('Erreur chargement produits:', e);
  }
}

// Rendu du tableau
function renderTable(data) {
  const tbody = document.getElementById('tbody');
  if (!data.length) {
    tbody.innerHTML = `<tr><td colspan="9"><div class="state">${ICON_INBOX}<div class="state-title">Aucun produit</div><div class="state-text">Aucun produit ne correspond à votre recherche. Ajoutez-en un avec le bouton « Ajouter produit ».</div></div></td></tr>`;
    return;
  }
  
  tbody.innerHTML = data.map(p => {
    const growthRate = p.salesGrowthRate;
    const growthColor = growthRate > 0 ? '#1D9E75' : (growthRate < 0 ? '#993C1D' : 'var(--muted)');
    const growthText = growthRate != null ? (growthRate * 100).toFixed(0) + '%' : '—';
    
    return `
      <tr>
        <td>${p.imageUrl
          ? `<img class="product-thumb" src="${escapeHtml(p.imageUrl)}" alt="${escapeHtml(p.name || '')}" loading="lazy" onerror="this.outerHTML='<div class=\\'product-thumb product-thumb-empty\\'></div>'">`
          : '<div class="product-thumb product-thumb-empty"></div>'}</td>
        <td style="font-weight:500">${escapeHtml(p.name || '—')}</td>
        <td><span class="cat-badge">${escapeHtml(p.categoryEnc || '—')}</span></td>
        <td style="font-family:var(--mono);font-size:12px">${p.unitPrice?.toFixed(2) || '—'}</td>
        <td style="font-family:var(--mono)">${p.stockQty ?? '—'}</td>
        <td style="font-family:var(--mono)">${p.sales30d ?? '—'}</td>
        <td style="font-family:var(--mono);color:${growthColor}">${growthText}</td>
        <td><span class="rating">${ICON_STAR}${p.rating ?? '—'}</span></td>
        <td><button class="btn-icon" onclick="deleteProduct('${p.id}')" title="Supprimer" aria-label="Supprimer ${escapeHtml(p.name || 'le produit')}">${ICON_TRASH}</button></td>
      </tr>
    `;
  }).join('');
}

// Filtrage des produits
function filterProducts() {
  const q = document.getElementById('search').value.toLowerCase();
  const filtered = products.filter(p => 
    (p.name || '').toLowerCase().includes(q) || 
    (p.categoryEnc || '').toLowerCase().includes(q)
  );
  renderTable(filtered);
}

// Ajout d'un produit
async function addProduct() {
  const payload = {
    name: document.getElementById('p-name').value,
    categoryEnc: document.getElementById('p-cat').value,
    seasonEnc: document.getElementById('p-season').value,
    unitPrice: parseFloat(document.getElementById('p-price').value) || 0,
    costPrice: parseFloat(document.getElementById('p-cost').value) || 0,
    stockQty: parseInt(document.getElementById('p-stock').value) || 0,
    daysOfStockRemaining: parseFloat(document.getElementById('p-days').value) || 0,
    sales7d: parseFloat(document.getElementById('p-s7').value) || 0,
    sales30d: parseFloat(document.getElementById('p-s30').value) || 0,
    sales90d: parseFloat(document.getElementById('p-s90').value) || 0,
    rating: parseFloat(document.getElementById('p-rating').value) || 0,
    reviewCount: parseInt(document.getElementById('p-reviews').value) || 0,
    month: parseInt(document.getElementById('p-month').value) || 1,
    marginPct: parseFloat(document.getElementById('p-margin').value) || 0,
    salesGrowthRate: parseFloat(document.getElementById('p-growth').value) || 0
  };
  
  // Validation simple
  if (!payload.name) {
    showToast('Le nom du produit est requis');
    return;
  }
  
  try {
    const response = await fetch(`${API}/api/products`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    
    if (!response.ok) throw new Error('Erreur lors de l\'ajout');
    
    closeModal();
    loadProducts();
    showToast('Produit ajouté avec succès !');
    
    // Réinitialiser le formulaire
    document.getElementById('p-name').value = '';
    document.getElementById('p-cat').value = '';
    document.getElementById('p-season').value = 'summer';
    document.getElementById('p-price').value = '';
    document.getElementById('p-cost').value = '';
    document.getElementById('p-stock').value = '';
    document.getElementById('p-days').value = '';
    document.getElementById('p-s7').value = '';
    document.getElementById('p-s30').value = '';
    document.getElementById('p-s90').value = '';
    document.getElementById('p-rating').value = '';
    document.getElementById('p-reviews').value = '';
    document.getElementById('p-month').value = '';
    document.getElementById('p-margin').value = '';
    document.getElementById('p-growth').value = '';
    
  } catch(e) {
    showToast('Erreur lors de l\'ajout du produit');
    console.error('Erreur:', e);
  }
}

// Suppression d'un produit
async function deleteProduct(id) {
  if (!confirm('Supprimer ce produit ? Cette action est irréversible.')) return;
  
  try {
    const response = await fetch(`${API}/api/products/${id}`, { method: 'DELETE' });
    
    if (!response.ok) throw new Error('Erreur lors de la suppression');
    
    loadProducts();
    showToast('Produit supprimé avec succès !');
  } catch(e) {
    showToast('Erreur lors de la suppression');
    console.error('Erreur:', e);
  }
}

// Gestion du modal
function openModal() {
  document.getElementById('modal').classList.add('show');
}

function closeModal() {
  document.getElementById('modal').classList.remove('show');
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
loadProducts();