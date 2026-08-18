// Illustration émoji des produits — style « HNCDCOMMERCE » (artifact).
// Les photos scrapées du web étaient hétérogènes et cassaient le design ;
// on affiche à la place un émoji déduit du nom (puis de la catégorie),
// posé sur la tuile douce de la maquette.

const KEYWORDS = [
  ['olive', '🫒'],
  ['huile', '🫒'],
  ['argan', '💧'],
  ['harissa', '🌶️'],
  ['piment', '🌶️'],
  ['datte', '🌴'],
  ['deglet', '🌴'],
  ['fouta', '🧵'],
  ['tissu', '🧵'],
  ['tissée', '🧵'],
  ['poterie', '🏺'],
  ['céramique', '🫖'],
  ['ceramique', '🫖'],
  ['savon', '🧼'],
  ['thé', '🍵'],
  ['the vert', '🍵'],
  ['café', '☕'],
  ['cafe', '☕'],
  ['tapis', '🪡'],
  ['miel', '🍯'],
  ['confiture', '🍯'],
  ['épice', '🌿'],
  ['epice', '🌿'],
  ['ras el hanout', '🌿'],
  ['menthe', '🌿'],
  ['panier', '🧺'],
  ['osier', '🧺'],
  ['fleur', '🌸'],
  ['oranger', '🌸'],
  ['lampe', '🪔'],
  ['bougie', '🕯️'],
  ['coussin', '🛋️'],
  ['bijou', '💍'],
  ['parfum', '🌸'],
  ['eau', '💧'],
  ['jus', '🧃'],
  ['chocolat', '🍫'],
  ['gâteau', '🍰'],
  ['pâtisserie', '🍰'],
  ['couscous', '🌾'],
  ['semoule', '🌾'],
  ['pain', '🥖'],
  ['fromage', '🧀'],
  ['robe', '👗'],
  ['chéchia', '🧢'],
  ['sac', '👜'],
  ['cuir', '👜'],
  ['sandale', '👡'],
  ['crème', '🧴'],
  ['creme', '🧴'],
  ['shampoing', '🧴'],
  ['khôl', '💄'],
  ['henné', '🌿'],
];

const CATEGORY_FALLBACK = {
  Épicerie: '🫒',
  Epicerie: '🫒',
  Artisanat: '🏺',
  Cosmétique: '🧴',
  Cosmetique: '🧴',
  Textile: '🧵',
  Boissons: '🍵',
};

export function productEmoji(name, category) {
  const n = (name || '').toLowerCase();
  for (const [kw, emoji] of KEYWORDS) {
    if (n.includes(kw)) return emoji;
  }
  return CATEGORY_FALLBACK[category] || '📦';
}
