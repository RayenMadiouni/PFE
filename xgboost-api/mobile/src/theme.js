// Design système "Mini ERP v1.0" — repris de la maquette (Mini ERP e-commerce tunisien)
export const colors = {
  bg: '#F2F4F8',
  card: '#FFFFFF',
  border: 'rgba(15,30,56,0.08)',
  text: '#0F1E38',
  muted: '#66738A',
  faint: '#9AA4B8',
  navy: '#0E1B33',
  navyText: '#B9C2D6',
  navySub: '#7787A3',
  primary: '#2857E8',
  primaryDark: '#1D43C0',
  primarySoft: '#E8EDFD',
  danger: '#C4453C',
  dangerSoft: '#FBE7E5',
  growth: '#0F9260',
  growthSoft: '#E3F5EC',
  stock: '#0E7E96',
  stockSoft: '#E2F2F6',
  promo: '#D97E33',
  promoSoft: '#FBEFE2',
  violet: '#6B5FC7',
  violetSoft: '#EDEBF7',
  star: '#E8B33C',
  online: '#2FBF7F',
};

// Métadonnées des 3 décisions du modèle (couleurs de la maquette)
export const DECISIONS = {
  HIGH_SALES_GROWTH: {
    label: 'Croissance',
    longLabel: 'Forte croissance',
    color: colors.growth,
    soft: colors.growthSoft,
  },
  INCREASE_STOCK: {
    label: 'Stock',
    longLabel: 'Réapprovisionner',
    color: colors.stock,
    soft: colors.stockSoft,
  },
  PUT_ON_PROMOTION: {
    label: 'Promotion',
    longLabel: 'En promotion',
    color: colors.promo,
    soft: colors.promoSoft,
  },
};

// Couleurs des catégories produits [fond, texte]
export const CAT_COLORS = {
  Épicerie: ['#E8EDFD', '#2857E8'],
  Artisanat: ['#FBEFE2', '#D97E33'],
  Cosmétique: ['#E2F2F6', '#0E7E96'],
  Textile: ['#E3F5EC', '#0F9260'],
  Boissons: ['#EDEBF7', '#6B5FC7'],
};

export function catColor(cat) {
  return CAT_COLORS[cat] || ['#EEF1F6', '#66738A'];
}

export const shadow = {
  shadowColor: '#0F1E38',
  shadowOpacity: 0.05,
  shadowRadius: 6,
  shadowOffset: { width: 0, height: 1 },
  elevation: 2,
};

export const shadowStrong = {
  shadowColor: '#0F1E38',
  shadowOpacity: 0.14,
  shadowRadius: 20,
  shadowOffset: { width: 0, height: 8 },
  elevation: 8,
};
