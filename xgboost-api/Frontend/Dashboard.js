const API_SPRING = 'http://localhost:8089';
let allPredictions = [];
let donutChart, barChart;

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

// Initialisation des graphiques
donutChart = new Chart(document.getElementById('donut'), {
  type: 'doughnut',
  data: {
    labels: ['Forte croissance', 'Réapprovisionner', 'Promotion'],
    datasets: [{ 
      data: [0,0,0], 
      backgroundColor: ['#1D9E75','#185FA5','#993C1D'], 
      borderWidth: 0 
    }]
  },
  options: {
    responsive: true, 
    maintainAspectRatio: false, 
    cutout: '65%',
    plugins: { 
      legend: { display: false } 
    }
  }
});

barChart = new Chart(document.getElementById('barChart'), {
  type: 'bar',
  data: { 
    labels: [], 
    datasets: [{ 
      label: 'Confiance (%)', 
      data: [], 
      backgroundColor: [], 
      borderRadius: 5 
    }] 
  },
  options: {
    responsive: true, 
    maintainAspectRatio: false,
    plugins: { 
      legend: { display: false } 
    },
    scales: {
      x: { 
        grid: { display: false }, 
        ticks: { font: { size: 11 }, color: '#666', maxRotation: 30 } 
      },
      y: { 
        min: 0, 
        max: 100, 
        grid: { color: 'rgba(0,0,0,0.05)' }, 
        ticks: { 
          font: { size: 11 }, 
          color: '#666', 
          callback: v => v + '%' 
        } 
      }
    }
  }
});

// États visuels (squelette / vide / erreur)
const SKELETON_ROWS = Array.from({ length: 4 }, () =>
  `<tr class="sk-row">${'<td><div class="skeleton"></div></td>'.repeat(5)}</tr>`
).join('');

const ICON_OFFLINE = '<svg class="state-icon" viewBox="0 0 24 24"><line x1="1" y1="1" x2="23" y2="23"/><path d="M16.72 11.06A10.94 10.94 0 0 1 19 12.55"/><path d="M5 12.55a10.94 10.94 0 0 1 5.17-2.39"/><path d="M10.71 5.05A16 16 0 0 1 22.58 9"/><path d="M1.42 9a15.91 15.91 0 0 1 4.7-2.88"/><path d="M8.53 16.11a6 6 0 0 1 6.95 0"/><line x1="12" y1="20" x2="12.01" y2="20"/></svg>';

const ICON_INBOX = '<svg class="state-icon" viewBox="0 0 24 24"><polyline points="22 12 16 12 14 15 10 15 8 12 2 12"/><path d="M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z"/></svg>';

// Chargement des données
async function loadDashboard() {
  document.getElementById('pred-tbody').innerHTML = SKELETON_ROWS;
  try {
    // Récupération des produits
    const products = await fetch(`${API_SPRING}/api/products`).then(r => r.json());
    document.getElementById('m-products').textContent = products.length;

    // Récupération des prédictions
    const preds = await fetch(`${API_SPRING}/api/predictions`).then(r => r.json());
    allPredictions = preds;

    const growth = preds.filter(p => p.decision === 'HIGH_SALES_GROWTH').length;
    const stock = preds.filter(p => p.decision === 'INCREASE_STOCK').length;
    const promo = preds.filter(p => p.decision === 'PUT_ON_PROMOTION').length;

    document.getElementById('m-growth').textContent = growth;
    document.getElementById('m-stock').textContent = stock;
    document.getElementById('m-promo').textContent = promo;

    // Mise à jour du donut
    donutChart.data.datasets[0].data = [growth, stock, promo];
    donutChart.update();

    // Mise à jour du bar chart
    const top10 = preds.slice(0, 10);
    barChart.data.labels = top10.map(p => p.productName ? p.productName.substring(0, 12) + '...' : 'Produit');
    barChart.data.datasets[0].data = top10.map(p => Math.round(p.confiance * 100));
    barChart.data.datasets[0].backgroundColor = top10.map(p => COLORS[p.decision] || '#7F77DD');
    barChart.update();

    // Remplissage du tableau
    renderTable(preds);

  } catch(e) {
    showToast('Erreur de connexion au serveur');
    document.getElementById('pred-tbody').innerHTML =
      `<tr><td colspan="5"><div class="state state-error">${ICON_OFFLINE}<div class="state-title">API indisponible</div><div class="state-text">Impossible de contacter le serveur Spring Boot sur <code>localhost:8089</code>.<br>Démarrez le backend puis réessayez.</div><button class="btn btn-outline" onclick="loadDashboard()">Réessayer</button></div></td></tr>`;
  }
}

// Rendu du tableau
function renderTable(data) {
  const tbody = document.getElementById('pred-tbody');
  if (!data.length) {
    tbody.innerHTML = `<tr><td colspan="5"><div class="state">${ICON_INBOX}<div class="state-title">Aucune prédiction</div><div class="state-text">Aucune recommandation ne correspond à ce filtre pour le moment.</div></div></td></tr>`;
    return;
  }
  
  tbody.innerHTML = data.map(p => {
    const conf = Math.round(p.confiance * 100);
    const date = p.predictedAt ? new Date(p.predictedAt).toLocaleDateString('fr-FR') : '—';
    return `
      <tr>
        <td style="font-weight:500">${p.productName || '—'}</td>
        <td><span class="badge ${BADGE[p.decision] || ''}">${LABELS[p.decision] || p.decision}</span></td>
        <td>
          <span style="font-size:12px;color:var(--muted);font-family:var(--mono)">${conf}%</span>
          <div class="conf-bar"><div class="conf-fill" style="width:${conf}%;background:${COLORS[p.decision]}"></div></div>
        </td>
        <td style="color:var(--muted);max-width:250px;font-size:12px">${p.recommandation || '—'}</td>
        <td style="color:var(--muted);font-family:var(--mono);font-size:11px;white-space:nowrap">${date}</td>
      </tr>
    `;
  }).join('');
}

// Filtrage du tableau
function filterTable(decision, btn) {
  document.querySelectorAll('.filter-btn').forEach(b => b.classList.remove('active'));
  btn.classList.add('active');
  const filtered = decision === 'all' ? allPredictions : allPredictions.filter(p => p.decision === decision);
  renderTable(filtered);
}

// Actualisation des données
async function refreshAll() {
  const btn = document.getElementById('btn-refresh');
  btn.disabled = true;
  try {
    await fetch(`${API_SPRING}/api/predictions/run`, { method: 'POST' });
    showToast('Prédictions actualisées !');
    await loadDashboard();
  } catch(e) {
    showToast('Erreur lors de l\'actualisation');
  }
  btn.disabled = false;
}

// Affichage des notifications
function showToast(msg) {
  const t = document.getElementById('toast');
  t.textContent = msg;
  t.classList.add('show');
  setTimeout(() => t.classList.remove('show'), 3000);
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

// Initialisation au chargement de la page
loadDashboard();