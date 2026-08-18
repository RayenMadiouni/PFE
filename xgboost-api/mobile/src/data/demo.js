// Données statiques de démonstration (reprises de la maquette Mini ERP).
// Elles sont affichées quand l'API Spring Boot est injoignable — les champs
// utilisent exactement la même forme que les réponses de l'API réelle.

export const DEMO_PRODUCTS = [
  { id: 'd1', name: "Huile d'olive Chemlali 1L", categoryEnc: 'Épicerie', unitPrice: 28, stockQty: 140, sales30d: 320, salesGrowthRate: 0.18, rating: 4.8 },
  { id: 'd2', name: 'Dattes Deglet Nour 500g', categoryEnc: 'Épicerie', unitPrice: 15, stockQty: 260, sales30d: 410, salesGrowthRate: 0.24, rating: 4.9 },
  { id: 'd3', name: 'Harissa artisanale 200g', categoryEnc: 'Épicerie', unitPrice: 8, stockQty: 85, sales30d: 190, salesGrowthRate: -0.06, rating: 4.5 },
  { id: 'd4', name: 'Miel de thym de Kroumirie 250g', categoryEnc: 'Épicerie', unitPrice: 34, stockQty: 48, sales30d: 120, salesGrowthRate: 0.22, rating: 4.7 },
  { id: 'd5', name: "Savon d'Alep 200g", categoryEnc: 'Cosmétique', unitPrice: 12, stockQty: 9, sales30d: 75, salesGrowthRate: 0.04, rating: 4.4 },
  { id: 'd6', name: 'Semoule fine 1kg', categoryEnc: 'Épicerie', unitPrice: 4, stockQty: 300, sales30d: 95, salesGrowthRate: -0.12, rating: 4.2 },
  { id: 'd7', name: 'Couscous complet 1kg', categoryEnc: 'Épicerie', unitPrice: 6, stockQty: 22, sales30d: 210, salesGrowthRate: 0.08, rating: 4.6 },
  { id: 'd8', name: 'Fouta tissée main', categoryEnc: 'Textile', unitPrice: 45, stockQty: 60, sales30d: 150, salesGrowthRate: 0.35, rating: 4.8 },
  { id: 'd9', name: 'Poterie de Nabeul — bol', categoryEnc: 'Artisanat', unitPrice: 22, stockQty: 110, sales30d: 40, salesGrowthRate: -0.15, rating: 4.3 },
  { id: 'd10', name: 'Ras el hanout 100g', categoryEnc: 'Épicerie', unitPrice: 9, stockQty: 14, sales30d: 130, salesGrowthRate: 0.06, rating: 4.5 },
  { id: 'd11', name: 'Thé vert à la menthe 200g', categoryEnc: 'Boissons', unitPrice: 7, stockQty: 190, sales30d: 240, salesGrowthRate: 0.11, rating: 4.4 },
  { id: 'd12', name: 'Makroudh de Kairouan 400g', categoryEnc: 'Épicerie', unitPrice: 18, stockQty: 35, sales30d: 88, salesGrowthRate: -0.04, rating: 4.6 },
  { id: 'd13', name: 'Café turc moulu 250g', categoryEnc: 'Boissons', unitPrice: 16, stockQty: 18, sales30d: 160, salesGrowthRate: 0.09, rating: 4.7 },
  { id: 'd14', name: 'Zgougou 500g', categoryEnc: 'Épicerie', unitPrice: 11, stockQty: 75, sales30d: 25, salesGrowthRate: -0.2, rating: 4.1 },
  { id: 'd15', name: 'Tapis kilim 120×180', categoryEnc: 'Artisanat', unitPrice: 320, stockQty: 12, sales30d: 18, salesGrowthRate: 0.28, rating: 4.9 },
  { id: 'd16', name: "Eau de fleur d'oranger 50cl", categoryEnc: 'Cosmétique', unitPrice: 14, stockQty: 8, sales30d: 65, salesGrowthRate: 0.07, rating: 4.5 },
  { id: 'd17', name: 'Amandes de Sfax 500g', categoryEnc: 'Épicerie', unitPrice: 26, stockQty: 95, sales30d: 175, salesGrowthRate: 0.16, rating: 4.8 },
  { id: 'd18', name: 'Confiture de figues 370g', categoryEnc: 'Épicerie', unitPrice: 13, stockQty: 55, sales30d: 70, salesGrowthRate: -0.08, rating: 4.3 },
];

export const DEMO_PREDICTIONS = [
  { id: 'p1', productName: "Huile d'olive Chemlali 1L", decision: 'HIGH_SALES_GROWTH', confiance: 0.92, recommandation: 'Augmenter le stock de 40 % avant la récolte : la demande dépasse les prévisions.', predictedAt: '2026-07-30' },
  { id: 'p2', productName: 'Dattes Deglet Nour 500g', decision: 'HIGH_SALES_GROWTH', confiance: 0.88, recommandation: 'Forte demande saisonnière à anticiper sur les 3 prochains mois.', predictedAt: '2026-07-30' },
  { id: 'p3', productName: 'Harissa artisanale 200g', decision: 'PUT_ON_PROMOTION', confiance: 0.74, recommandation: 'Créer une offre -15 % pour écouler le lot avant renouvellement.', predictedAt: '2026-07-29' },
  { id: 'p4', productName: 'Miel de thym de Kroumirie 250g', decision: 'HIGH_SALES_GROWTH', confiance: 0.85, recommandation: 'Ventes en hausse de 22 % sur 30 jours, marge confortable.', predictedAt: '2026-07-29' },
  { id: 'p5', productName: "Savon d'Alep 200g", decision: 'INCREASE_STOCK', confiance: 0.68, recommandation: 'Stock sous le seuil critique : réapprovisionner 120 unités.', predictedAt: '2026-07-29' },
  { id: 'p6', productName: 'Semoule fine 1kg', decision: 'PUT_ON_PROMOTION', confiance: 0.71, recommandation: 'Rotation lente : une remise groupée avec le couscous est conseillée.', predictedAt: '2026-07-28' },
  { id: 'p7', productName: 'Couscous complet 1kg', decision: 'INCREASE_STOCK', confiance: 0.66, recommandation: 'Rupture prévue dans 9 jours au rythme de vente actuel.', predictedAt: '2026-07-28' },
  { id: 'p8', productName: 'Fouta tissée main', decision: 'HIGH_SALES_GROWTH', confiance: 0.9, recommandation: 'Pic touristique estival : +35 % de ventes, renforcer la mise en avant.', predictedAt: '2026-07-28' },
  { id: 'p9', productName: 'Poterie de Nabeul — bol', decision: 'PUT_ON_PROMOTION', confiance: 0.63, recommandation: 'Baisse saisonnière : proposer un bundle avec la fouta.', predictedAt: '2026-07-27' },
  { id: 'p10', productName: 'Ras el hanout 100g', decision: 'INCREASE_STOCK', confiance: 0.72, recommandation: "Réapprovisionner avant l'Aïd, délai fournisseur de 2 semaines.", predictedAt: '2026-07-27' },
  { id: 'p11', productName: 'Thé vert à la menthe 200g', decision: 'HIGH_SALES_GROWTH', confiance: 0.81, recommandation: 'Tendance stable à la hausse, aucun ajustement de prix nécessaire.', predictedAt: '2026-07-26' },
  { id: 'p12', productName: 'Makroudh de Kairouan 400g', decision: 'PUT_ON_PROMOTION', confiance: 0.69, recommandation: 'DLC proche : promotion flash de 48 h recommandée.', predictedAt: '2026-07-26' },
  { id: 'p13', productName: 'Café turc moulu 250g', decision: 'INCREASE_STOCK', confiance: 0.75, recommandation: 'Délai fournisseur long : commander maintenant pour éviter la rupture.', predictedAt: '2026-07-25' },
  { id: 'p14', productName: 'Zgougou 500g', decision: 'PUT_ON_PROMOTION', confiance: 0.61, recommandation: "Hors saison : déstockage progressif jusqu'en octobre.", predictedAt: '2026-07-25' },
  { id: 'p15', productName: 'Tapis kilim 120×180', decision: 'HIGH_SALES_GROWTH', confiance: 0.84, recommandation: 'Demande export en hausse, envisager une déclinaison 160×230.', predictedAt: '2026-07-24' },
  { id: 'p16', productName: "Eau de fleur d'oranger 50cl", decision: 'INCREASE_STOCK', confiance: 0.7, recommandation: 'Stock critique : 8 unités restantes, commande urgente.', predictedAt: '2026-07-24' },
  { id: 'p17', productName: 'Amandes de Sfax 500g', decision: 'HIGH_SALES_GROWTH', confiance: 0.87, recommandation: "Marge élevée : pousser la visibilité en page d'accueil.", predictedAt: '2026-07-23' },
  { id: 'p18', productName: 'Confiture de figues 370g', decision: 'PUT_ON_PROMOTION', confiance: 0.65, recommandation: 'Concurrence forte : ajuster le prix de 13 à 11 TND.', predictedAt: '2026-07-23' },
];

export const DEMO_CLIENTS = [
  { id: 'c1', name: 'Ahmed Ben Salah', email: 'ahmed.bensalah@gmail.com', phone: '+216 22 415 890', region: 'Tunis', segment: 'B2C', customerType: 'returning', totalPurchases: 14 },
  { id: 'c2', name: 'Fatma Trabelsi', email: 'fatma.trabelsi@yahoo.fr', phone: '+216 98 220 143', region: 'Sfax', segment: 'B2C', customerType: 'returning', totalPurchases: 8 },
  { id: 'c3', name: 'Carthage Distribution', email: 'contact@carthagedistrib.tn', phone: '+216 71 845 200', region: 'Tunis', segment: 'B2B', customerType: 'returning', totalPurchases: 62 },
  { id: 'c4', name: 'Mongi Gharbi', email: 'mongi.gharbi@gmail.com', phone: '+216 55 302 774', region: 'Sousse', segment: 'B2C', customerType: 'new', totalPurchases: 5 },
  { id: 'c5', name: 'Leïla Bouazizi', email: 'leila.bouazizi@outlook.com', phone: '+216 20 118 365', region: 'Nabeul', segment: 'B2C', customerType: 'returning', totalPurchases: 21 },
  { id: 'c6', name: 'Épicerie du Sahel', email: 'gerant@epiceriesahel.tn', phone: '+216 73 460 912', region: 'Monastir', segment: 'B2B', customerType: 'returning', totalPurchases: 48 },
  { id: 'c7', name: 'Sana Mejri', email: 'sana.mejri@gmail.com', phone: '+216 97 534 621', region: 'Ariana', segment: 'B2C', customerType: 'returning', totalPurchases: 11 },
  { id: 'c8', name: 'Karim Jlassi', email: 'karim.jlassi@gmail.com', phone: '+216 23 774 508', region: 'Bizerte', segment: 'B2C', customerType: 'new', totalPurchases: 3 },
  { id: 'c9', name: 'SARL Médina Market', email: 'achats@medinamarket.tn', phone: '+216 71 332 645', region: 'Tunis', segment: 'B2B', customerType: 'returning', totalPurchases: 87 },
  { id: 'c10', name: 'Nadia Hammami', email: 'nadia.hammami@gmail.com', phone: '+216 58 906 234', region: 'Kairouan', segment: 'B2C', customerType: 'returning', totalPurchases: 9 },
  { id: 'c11', name: 'Youssef Ben Amor', email: 'youssef.benamor@hotmail.fr', phone: '+216 21 640 187', region: 'Gabès', segment: 'B2C', customerType: 'new', totalPurchases: 6 },
  { id: 'c12', name: 'Coopérative El Izdihar', email: 'coop.elizdihar@planet.tn', phone: '+216 76 210 455', region: 'Médenine', segment: 'B2B', customerType: 'returning', totalPurchases: 34 },
  { id: 'c13', name: 'Rim Chaabane', email: 'rim.chaabane@gmail.com', phone: '+216 94 782 310', region: 'Sousse', segment: 'B2C', customerType: 'returning', totalPurchases: 17 },
  { id: 'c14', name: 'Hichem Baccouche', email: 'hichem.bacc@gmail.com', phone: '+216 26 453 098', region: 'Sfax', segment: 'B2C', customerType: 'returning', totalPurchases: 12 },
  { id: 'c15', name: 'Boutique Sidi Bou', email: 'hello@sidibou.tn', phone: '+216 71 748 366', region: 'Tunis', segment: 'B2B', customerType: 'returning', totalPurchases: 29 },
  { id: 'c16', name: 'Amel Zouari', email: 'amel.zouari@gmail.com', phone: '+216 50 217 843', region: 'Nabeul', segment: 'B2C', customerType: 'new', totalPurchases: 7 },
];

// Catalogue statique de l'Espace Client (boutique)
export const SHOP_PRODUCTS = [
  { name: "Huile d'olive Chemlali 1L", cat: 'Épicerie', price: 28, rating: 4.8, stock: 140 },
  { name: 'Dattes Deglet Nour 500g', cat: 'Épicerie', price: 15, rating: 4.9, stock: 260 },
  { name: 'Harissa artisanale 200g', cat: 'Épicerie', price: 8, oldPrice: 10, rating: 4.5, stock: 85, promo: true },
  { name: 'Miel de thym de Kroumirie 250g', cat: 'Épicerie', price: 34, rating: 4.7, stock: 48 },
  { name: "Savon d'Alep 200g", cat: 'Cosmétique', price: 12, rating: 4.4, stock: 9 },
  { name: 'Semoule fine 1kg', cat: 'Épicerie', price: 4, oldPrice: 5, rating: 4.2, stock: 300, promo: true },
  { name: 'Couscous complet 1kg', cat: 'Épicerie', price: 6, rating: 4.6, stock: 22 },
  { name: 'Fouta tissée main', cat: 'Textile', price: 45, rating: 4.8, stock: 60 },
  { name: 'Poterie de Nabeul — bol', cat: 'Artisanat', price: 22, oldPrice: 26, rating: 4.3, stock: 110, promo: true },
  { name: 'Ras el hanout 100g', cat: 'Épicerie', price: 9, rating: 4.5, stock: 14 },
  { name: 'Thé vert à la menthe 200g', cat: 'Boissons', price: 7, rating: 4.4, stock: 190 },
  { name: 'Makroudh de Kairouan 400g', cat: 'Épicerie', price: 18, rating: 4.6, stock: 35 },
  { name: 'Café turc moulu 250g', cat: 'Boissons', price: 16, rating: 4.7, stock: 18 },
  { name: 'Tapis kilim 120×180', cat: 'Artisanat', price: 320, rating: 4.9, stock: 12 },
  { name: "Eau de fleur d'oranger 50cl", cat: 'Cosmétique', price: 14, rating: 4.5, stock: 8 },
  { name: 'Amandes de Sfax 500g', cat: 'Épicerie', price: 26, rating: 4.8, stock: 95 },
  { name: 'Confiture de figues 370g', cat: 'Épicerie', price: 13, oldPrice: 15, rating: 4.3, stock: 55, promo: true },
  { name: 'Fricassés — kit maison', cat: 'Épicerie', price: 11, rating: 4.4, stock: 40 },
];

// File de validation du scraper LLM (reprise du vrai pending_validations.json :
// produits similaires trouvés sur le web avec un score 60-84, en attente de
// validation manuelle). `payload` = corps prêt pour POST /api/products.
function pendingPayload(name, categoryEnc, month) {
  return {
    name,
    categoryEnc,
    seasonEnc: 'All',
    unitPrice: 0,
    costPrice: 0,
    stockQty: 50,
    daysOfStockRemaining: 30,
    sales7d: 0,
    sales30d: 0,
    sales90d: 0,
    rating: 0,
    reviewCount: 0,
    month,
    marginPct: 30,
    salesGrowthRate: 0,
  };
}

export const DEMO_PENDING = [
  {
    id: 'v1',
    name: 'BLKE Max Mini Smartphone 4G',
    score: 80,
    source: 'web',
    url: 'https://www.amazon.fr/BLKE-Max-Smartphone-téléphone-débloqué/dp/B0DYNP4YQH',
    triggeredBy: 'Samsung Galaxy A54',
    recommendation: 'Produit avec des caractéristiques intéressantes pour la catégorie de téléphonie',
    date: '2026-08-03',
    payload: pendingPayload('BLKE Max Mini Smartphone 4G', 'Telephonie', 8),
  },
  {
    id: 'v2',
    name: 'Realme 8i',
    score: 80,
    source: 'generic',
    url: 'https://actu.meilleurmobile.com/test-du-realme-8i-un-bel-ecran-tactile-accessible-a-tous_210469',
    triggeredBy: 'Samsung Galaxy A54',
    recommendation: 'Produit récent avec écran tactile et bonne qualité de construction',
    date: '2026-08-03',
    payload: pendingPayload('Realme 8i', 'Telephonie', 8),
  },
  {
    id: 'v3',
    name: "APPLE MacBook Air 13'' M2 Gris Sidéral 16 Go/256 Go",
    score: 80,
    source: 'generic',
    url: 'https://www.ubaldi.com/informatique-telephone/ordinateur/ordinateur-portable/apple/ordinateur-portable-apple--macbook-air-13-m2-gris-sideral-16-go-256-go--70778622.php',
    triggeredBy: 'MacBook Air M2',
    recommendation: 'Produit avec spécifications détaillées et source fiable',
    date: '2026-07-22',
    payload: pendingPayload("APPLE MacBook Air 13'' M2 Gris Sidéral 16 Go/256 Go", 'Informatique', 7),
  },
  {
    id: 'v4',
    name: '4G Mobile Phones',
    score: 75,
    source: 'amazon',
    url: 'https://www.amazon.com/4G-Mobile-Phones/s?k=4G+Mobile+Phones',
    triggeredBy: null,
    recommendation: 'Produit pertinent pour la catégorie de téléphonie, mais avec moins de détails',
    date: '2026-08-03',
    payload: pendingPayload('4G Mobile Phones', 'Telephonie', 8),
  },
  {
    id: 'v5',
    name: 'OPPO téléphone avec appareil photo à écran tactile',
    score: 75,
    source: 'generic',
    url: 'https://www.notebookcheck.biz/L-OPPO-depose-un-brevet-pour-un-telephone-dote-d-un-appareil-photo-a-ecran-tactile-rond.505751.0.html',
    triggeredBy: 'Samsung Galaxy A54',
    recommendation: 'Produit innovant avec écran tactile et appareil photo de qualité',
    date: '2026-08-03',
    payload: pendingPayload('OPPO téléphone avec appareil photo à écran tactile', 'Telephonie', 8),
  },
  {
    id: 'v6',
    name: 'MacBook Air M2',
    score: 70,
    source: 'tayara',
    url: 'https://www.tayara.tn/listing/k/macbook-air-m2/',
    triggeredBy: 'MacBook Air M2',
    recommendation: 'Produit avec processeur M2 et source locale',
    date: '2026-07-22',
    payload: pendingPayload('MacBook Air M2', 'Informatique', 7),
  },
  {
    id: 'v7',
    name: 'Téléphone TTfone TT970 4G à écran tactile',
    score: 70,
    source: 'web',
    url: 'https://www.ttfone.com/fr/products/ttfone-tt970',
    triggeredBy: null,
    recommendation: 'Produit pertinent dans la catégorie de la téléphonie avec un potentiel commercial intéressant',
    date: '2026-08-03',
    payload: pendingPayload('Téléphone TTfone TT970 4G à écran tactile', 'Telephonie', 8),
  },
  {
    id: 'v8',
    name: 'MacBook Air M2 Neuf',
    score: 65,
    source: 'tayara',
    url: 'https://www.tayara.tn/item/ordinateurs/tunis/tunis/macbook-air-m2-neuf/6a4a4f974956ba003a39be07/',
    triggeredBy: 'MacBook Air M2',
    recommendation: 'Produit neuf avec processeur M2 et source locale',
    date: '2026-07-22',
    payload: pendingPayload('MacBook Air M2 Neuf', 'Informatique', 7),
  },
  {
    id: 'v9',
    name: 'Samsung Galaxy A25',
    score: 60,
    source: 'jumia',
    url: 'https://www.jumia.com.tn/samsung-galaxy-a25-6.5-fhd-8-go-256-go-5000-mah-5-g-blue-black-1-an-de-garantie-816644.html',
    triggeredBy: 'Samsung Galaxy A54',
    recommendation: 'Produit similaire avec des caractéristiques proches du Samsung Galaxy A54, mais manque de données',
    date: '2026-07-03',
    payload: pendingPayload('Samsung Galaxy A25', 'Telephonie', 7),
  },
];

// Réponses du conseiller virtuel (chatbot de l'Espace Client).
// `catalog` = produits réels chargés depuis MongoDB (repli : SHOP_PRODUCTS).
export function botReply(userText, catalog) {
  const products = catalog && catalog.length ? catalog : SHOP_PRODUCTS;
  const t = (userText || '').toLowerCase();
  const fmtPrice = (v) => `${Math.round((v || 0) * 100) / 100} TND`;
  const inPromo = products.filter((p) => p.promo);
  const lowStock = products.filter((p) => (p.stock ?? 99) < 15);

  // Question sur un produit précis du catalogue ?
  const asked = products.find((p) =>
    (p.name || '')
      .toLowerCase()
      .split(/[\s'—×-]+/)
      .some((w) => w.length > 3 && t.includes(w))
  );

  if (t.includes('promo') || t.includes('offre') || t.includes('remise')) {
    if (!inPromo.length)
      return "Aucune promotion en cours pour le moment — revenez bientôt, de nouvelles offres arrivent chaque semaine !";
    return (
      'Nous avons ' + inPromo.length + ' produit(s) en promotion en ce moment :\n' +
      inPromo.slice(0, 5).map((p) => '• ' + p.name + ' — ' + fmtPrice(p.price)).join('\n')
    );
  }
  if (t.includes('livraison'))
    return "La livraison est assurée sur toute la Tunisie en 2 à 4 jours ouvrés. Elle est gratuite à partir de 80 TND d'achat, sinon 7 TND.";
  if (t.includes('commande') || t.includes('suivi'))
    return 'Votre dernière commande #TN-2483 (3 articles, 61 TND) a été expédiée hier depuis Tunis. Livraison estimée : demain avant 18 h.';
  if (t.includes('stock') || t.includes('disponib')) {
    if (!lowStock.length) return 'Bonne nouvelle : tous nos produits sont actuellement disponibles en stock !';
    return (
      'Attention, ' + lowStock.length + ' produit(s) sont presque épuisés :\n' +
      lowStock.slice(0, 4).map((p) => `• ${p.name} (${p.stock} restants)`).join('\n') +
      '\nNe tardez pas !'
    );
  }
  if (asked)
    return `${asked.name} : ${fmtPrice(asked.price)}, note ${String(asked.rating ?? '—').replace('.', ',')}/5. ` +
      ((asked.stock ?? 0) > 0 ? `Il en reste ${asked.stock} en stock.` : 'Actuellement en rupture de stock.');
  if (t.includes('cadeau') || t.includes('offrir') || t.includes('idée')) {
    const top = [...products].sort((a, b) => (b.rating || 0) - (a.rating || 0)).slice(0, 3);
    const total = Math.round(top.reduce((s, p) => s + (p.price || 0), 0) * 100) / 100;
    return (
      'Belle idée de coffret cadeau avec nos produits les mieux notés :\n' +
      top.map((p) => `• ${p.name} — ${fmtPrice(p.price)}`).join('\n') +
      `\nTotal : ${total} TND${total >= 80 ? ', livraison offerte' : ''}.`
    );
  }
  if (t.includes('paiement') || t.includes('payer'))
    return 'Nous acceptons le paiement à la livraison, les cartes bancaires tunisiennes (CIB) et les virements. Le paiement en ligne est 100 % sécurisé.';
  if (t.includes('merci'))
    return "Avec plaisir ! N'hésitez pas si vous avez d'autres questions. 🙂";
  if (t.includes('bonjour') || t.includes('salut') || t.includes('salam'))
    return "Bonjour ! Comment puis-je vous aider aujourd'hui ? Je peux vous parler des promotions, de la livraison ou vous conseiller un produit.";
  return "Je peux vous renseigner sur : les promotions en cours, les délais de livraison, le suivi de votre commande, la disponibilité d'un produit ou des idées cadeaux. Que souhaitez-vous savoir ?";
}
