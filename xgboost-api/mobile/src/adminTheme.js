import { createContext, useContext } from 'react';

// Thème « HNCDCOMMERCE — Espace Admin » (artifact Claude Design).
// Monothème prune sombre par défaut, avec un mode clair basculable
// depuis la barre d'application. Toutes les couleurs de l'espace admin
// passent par cette palette.
export const ADMIN_PALETTES = {
  dark: {
    mode: 'dark',
    bg: '#211230',
    bgSoft: '#2B1A3D',
    card: '#2B1A3D',
    cardLine: '#3D2A50',
    ink: '#F4EFF8',
    muted: '#A796B8',
    accent: '#F5A623',
    accentInk: '#2A1503',
    accentSoft: 'rgba(245,166,35,0.14)',
    accentIcon: '#F5A623',
    field: '#251536',
    fieldLine: '#453257',
    ok: '#34C088',
    okSoft: 'rgba(52,192,136,0.14)',
    warn: '#E8A13C',
    warnSoft: 'rgba(232,161,60,0.15)',
    bad: '#F07178',
    badSoft: 'rgba(240,113,120,0.14)',
    // Palette graphiques — validée CVD sur fond #2B1A3D
    catGrowth: '#2B9FE0',
    catStock: '#C47D0A',
    catPromo: '#9D79F2',
    tagGrowthBg: 'rgba(43,159,224,0.15)',
    tagGrowthInk: '#6FC0EE',
    tagStockBg: 'rgba(196,125,10,0.18)',
    tagStockInk: '#E8B369',
    tagPromoBg: 'rgba(157,121,242,0.16)',
    tagPromoInk: '#BDA4F7',
  },
  light: {
    mode: 'light',
    bg: '#F6F2FA',
    bgSoft: '#FFFFFF',
    card: '#FFFFFF',
    cardLine: '#E7E0EF',
    ink: '#2A1836',
    muted: '#7B6E89',
    accent: '#F5A623',
    accentInk: '#2A1503',
    accentSoft: 'rgba(196,125,10,0.14)',
    accentIcon: '#B87708',
    field: '#F2EDF7',
    fieldLine: '#DED5EA',
    ok: '#1B9E63',
    okSoft: 'rgba(27,158,99,0.12)',
    warn: '#B87708',
    warnSoft: 'rgba(184,119,8,0.13)',
    bad: '#D33F49',
    badSoft: 'rgba(211,63,73,0.12)',
    catGrowth: '#2B9FE0',
    catStock: '#C47D0A',
    catPromo: '#9D79F2',
    tagGrowthBg: 'rgba(43,159,224,0.14)',
    tagGrowthInk: '#146FA8',
    tagStockBg: 'rgba(196,125,10,0.14)',
    tagStockInk: '#8F5B06',
    tagPromoBg: 'rgba(157,121,242,0.15)',
    tagPromoInk: '#6A45D6',
  },
};

export const AdminThemeContext = createContext(null);

// null en dehors de l'espace admin → les composants partagés gardent
// leur style historique (espace client inchangé).
export const useAdminPalette = () => useContext(AdminThemeContext);

// Décisions du modèle ML mappées sur la palette graphique du design
export function decisionMeta(P) {
  return {
    HIGH_SALES_GROWTH: {
      label: 'Croissance',
      color: P.catGrowth,
      soft: P.tagGrowthBg,
      ink: P.tagGrowthInk,
    },
    INCREASE_STOCK: {
      label: 'Stock',
      color: P.catStock,
      soft: P.tagStockBg,
      ink: P.tagStockInk,
    },
    PUT_ON_PROMOTION: {
      label: 'Promotion',
      color: P.catPromo,
      soft: P.tagPromoBg,
      ink: P.tagPromoInk,
    },
  };
}
