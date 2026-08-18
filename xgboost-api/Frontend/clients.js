const API = 'http://localhost:8089';
let clients = [];

// États visuels (squelette / vide / erreur)
const SKELETON_ROWS = Array.from({ length: 3 }, () =>
  `<tr class="sk-row"><td><div class="skeleton" style="width:28px;height:28px;border-radius:50%"></div></td>${'<td><div class="skeleton"></div></td>'.repeat(8)}</tr>`
).join('');

const ICON_OFFLINE = '<svg class="state-icon" viewBox="0 0 24 24"><line x1="1" y1="1" x2="23" y2="23"/><path d="M16.72 11.06A10.94 10.94 0 0 1 19 12.55"/><path d="M5 12.55a10.94 10.94 0 0 1 5.17-2.39"/><path d="M10.71 5.05A16 16 0 0 1 22.58 9"/><path d="M1.42 9a15.91 15.91 0 0 1 4.7-2.88"/><path d="M8.53 16.11a6 6 0 0 1 6.95 0"/><line x1="12" y1="20" x2="12.01" y2="20"/></svg>';

const ICON_INBOX = '<svg class="state-icon" viewBox="0 0 24 24"><polyline points="22 12 16 12 14 15 10 15 8 12 2 12"/><path d="M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z"/></svg>';

const ICON_TRASH = '<svg class="icon" width="14" height="14" viewBox="0 0 24 24" aria-hidden="true"><polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/><line x1="10" y1="11" x2="10" y2="17"/><line x1="14" y1="11" x2="14" y2="17"/></svg>';

// Chargement des clients
async function loadClients() {
  document.getElementById('tbody').innerHTML = SKELETON_ROWS;
  try {
    const data = await fetch(`${API}/api/clients`).then(r => r.json());
    clients = data;
    document.getElementById('count').textContent = data.length;
    document.getElementById('m-total').textContent = data.length;
    document.getElementById('m-b2c').textContent = data.filter(c => c.segment === 'B2C').length;
    document.getElementById('m-b2b').textContent = data.filter(c => c.segment === 'B2B').length;
    renderTable(data);
  } catch(e) {
    document.getElementById('tbody').innerHTML = `<tr><td colspan="9"><div class="state state-error">${ICON_OFFLINE}<div class="state-title">API indisponible</div><div class="state-text">Impossible de contacter le serveur Spring Boot sur <code>localhost:8089</code>.<br>Démarrez le backend puis réessayez.</div><button class="btn btn-outline" onclick="loadClients()">Réessayer</button></div></td></tr>`;
    console.error('Erreur chargement clients:', e);
  }
}

// Rendu du tableau
function renderTable(data) {
  const tbody = document.getElementById('tbody');
  if (!data.length) {
    tbody.innerHTML = `<tr><td colspan="9"><div class="state">${ICON_INBOX}<div class="state-title">Aucun client</div><div class="state-text">Aucun client ne correspond à votre recherche. Ajoutez-en un avec le bouton « Ajouter client ».</div></div></td></tr>`;
    return;
  }
  
  tbody.innerHTML = data.map(c => `
    <tr>
      <td><div class="avatar-cell">${escapeHtml((c.name || '?')[0].toUpperCase())}</div></td>
      <td style="font-weight:500">${escapeHtml(c.name || '—')}</td>
      <td style="color:var(--muted);font-size:12px">${escapeHtml(c.email || '—')}</td>
      <td style="font-family:var(--mono);font-size:12px">${escapeHtml(c.phone || '—')}</td>
      <td>${escapeHtml(c.region || '—')}</td>
      <td><span class="seg-badge ${c.segment === 'B2C' ? 'seg-b2c' : 'seg-b2b'}">${escapeHtml(c.segment || '—')}</span></td>
      <td><span class="type-badge">${escapeHtml(c.customerType || '—')}</span></td>
      <td style="font-family:var(--mono);font-size:12px">${(c.totalPurchases || 0).toFixed(2)}</td>
      <td><button class="btn-icon" onclick="deleteClient('${c.id}')" title="Supprimer" aria-label="Supprimer ${escapeHtml(c.name || 'le client')}">${ICON_TRASH}</button></td>
    </tr>
  `).join('');
}

// Filtrage des clients
function filterClients() {
  const q = document.getElementById('search').value.toLowerCase();
  const filtered = clients.filter(c => 
    (c.name || '').toLowerCase().includes(q) || 
    (c.email || '').toLowerCase().includes(q) || 
    (c.region || '').toLowerCase().includes(q)
  );
  renderTable(filtered);
}

// Ajout d'un client
async function addClient() {
  const payload = {
    name: document.getElementById('c-name').value,
    email: document.getElementById('c-email').value,
    phone: document.getElementById('c-phone').value,
    region: document.getElementById('c-region').value,
    segment: document.getElementById('c-segment').value,
    customerType: document.getElementById('c-type').value,
    totalPurchases: parseFloat(document.getElementById('c-purchases').value) || 0
  };
  
  // Validation simple
  if (!payload.name) {
    showToast('Le nom est requis');
    return;
  }
  
  try {
    const response = await fetch(`${API}/api/clients`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    
    if (!response.ok) throw new Error('Erreur lors de l\'ajout');
    
    closeModal();
    loadClients();
    showToast('Client ajouté avec succès !');
    
    // Réinitialiser le formulaire
    document.getElementById('c-name').value = '';
    document.getElementById('c-email').value = '';
    document.getElementById('c-phone').value = '';
    document.getElementById('c-region').value = '';
    document.getElementById('c-segment').value = 'B2C';
    document.getElementById('c-type').value = 'new';
    document.getElementById('c-purchases').value = '0';
    
  } catch(e) {
    showToast('Erreur lors de l\'ajout du client');
    console.error('Erreur:', e);
  }
}

// Suppression d'un client
async function deleteClient(id) {
  if (!confirm('Supprimer ce client ? Cette action est irréversible.')) return;
  
  try {
    const response = await fetch(`${API}/api/clients/${id}`, { method: 'DELETE' });
    
    if (!response.ok) throw new Error('Erreur lors de la suppression');
    
    loadClients();
    showToast('Client supprimé avec succès !');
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
loadClients();