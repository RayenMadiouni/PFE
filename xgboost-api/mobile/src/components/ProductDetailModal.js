import React from 'react';
import {
  Modal,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  View,
  TouchableOpacity,
} from 'react-native';
import { useAdminPalette } from '../adminTheme';
import { productEmoji } from '../utils/productEmoji';
import ProductImage from './ProductImage';

const SEASON_LABELS = {
  summer: 'Été',
  winter: 'Hiver',
  spring: 'Printemps',
  fall: 'Automne',
};

const MONTHS = [
  'Janvier', 'Février', 'Mars', 'Avril', 'Mai', 'Juin',
  'Juillet', 'Août', 'Septembre', 'Octobre', 'Novembre', 'Décembre',
];

const fmtMoney = (v) => (v != null ? `${v} TND` : '—');
const fmtPct = (v) => (v != null ? `${(v * 100).toFixed(0)} %` : '—');
const fmtNum = (v) => (v != null ? String(v) : '—');
const fmtDate = (v) => {
  if (!v) return '—';
  // LocalDateTime Jackson : soit ISO "2026-08-18T10:30:00", soit tableau [y,m,d,...]
  const d = Array.isArray(v) ? new Date(v[0], v[1] - 1, v[2]) : new Date(v);
  if (isNaN(d)) return '—';
  return d.toLocaleDateString('fr-FR', { day: 'numeric', month: 'long', year: 'numeric' });
};

// Fiche détaillée d'un produit — ouverte au tap sur une carte de la liste admin.
export default function ProductDetailModal({ visible, product: p, onClose }) {
  const P = useAdminPalette();
  if (!p) return null;

  const growth = p.salesGrowthRate;
  const growthColor = growth > 0 ? P.ok : growth < 0 ? P.bad : P.muted;
  const lowStock = (p.stockQty ?? 99) < 15;

  const Stat = ({ label, value, color }) => (
    <View style={[styles.stat, { backgroundColor: P.card, borderColor: P.cardLine }]}>
      <Text style={[styles.statLabel, { color: P.muted }]}>{label}</Text>
      <Text style={[styles.statValue, { color: color || P.ink }]}>{value}</Text>
    </View>
  );

  const Section = ({ title }) => (
    <Text style={[styles.section, { color: P.muted }]}>{title}</Text>
  );

  return (
    <Modal visible={visible} animationType="slide" transparent onRequestClose={onClose}>
      <Pressable style={styles.backdrop} onPress={onClose}>
        <Pressable style={[styles.sheet, { backgroundColor: P.bgSoft }]} onPress={() => {}}>
          <View style={[styles.handle, { backgroundColor: P.cardLine }]} />
          <View style={styles.headerRow}>
            <Text style={[styles.title, { color: P.ink }]}>Détails du produit</Text>
            <TouchableOpacity onPress={onClose} hitSlop={12}>
              <Text style={[styles.close, { color: P.muted }]}>✕</Text>
            </TouchableOpacity>
          </View>

          <ScrollView showsVerticalScrollIndicator={false}>
            {/* En-tête : visuel + nom + tags */}
            <View style={styles.head}>
              <View style={[styles.tile, { backgroundColor: P.field, borderColor: P.cardLine }]}>
                <Text style={styles.tileEmoji}>{productEmoji(p.name, p.categoryEnc)}</Text>
                <ProductImage uri={p.imageUrl} rounded={16} />
              </View>
              <View style={{ flex: 1, minWidth: 0 }}>
                <Text style={[styles.name, { color: P.ink }]}>{p.name || '—'}</Text>
                <View style={styles.tags}>
                  {!!p.categoryEnc && (
                    <View style={[styles.tag, { backgroundColor: P.field }]}>
                      <Text style={[styles.tagText, { color: P.muted }]}>{p.categoryEnc}</Text>
                    </View>
                  )}
                  {!!p.seasonEnc && (
                    <View style={[styles.tag, { backgroundColor: P.field }]}>
                      <Text style={[styles.tagText, { color: P.muted }]}>
                        {SEASON_LABELS[p.seasonEnc] || p.seasonEnc}
                      </Text>
                    </View>
                  )}
                  <Text style={[styles.stars, { color: P.accentIcon }]}>
                    ★ {p.rating != null ? String(p.rating).replace('.', ',') : '—'}
                    {p.reviewCount != null ? `  (${p.reviewCount} avis)` : ''}
                  </Text>
                </View>
              </View>
            </View>

            <Section title="Prix & marge" />
            <View style={styles.grid}>
              <Stat label="Prix de vente" value={fmtMoney(p.unitPrice)} />
              <Stat label="Coût unitaire" value={fmtMoney(p.costPrice)} />
              <Stat label="Marge" value={fmtPct(p.marginPct)} />
            </View>

            <Section title="Stock" />
            <View style={styles.grid}>
              <Stat
                label="Quantité"
                value={fmtNum(p.stockQty)}
                color={lowStock ? P.bad : P.ok}
              />
              <Stat label="Jours restants" value={fmtNum(p.daysOfStockRemaining)} />
            </View>

            <Section title="Ventes" />
            <View style={styles.grid}>
              <Stat label="7 jours" value={fmtNum(p.sales7d)} />
              <Stat label="30 jours" value={fmtNum(p.sales30d)} />
              <Stat label="90 jours" value={fmtNum(p.sales90d)} />
            </View>
            <View style={styles.grid}>
              <Stat
                label="Croissance"
                value={`${growth > 0 ? '+' : ''}${fmtPct(growth)}`}
                color={growthColor}
              />
              <Stat
                label="Mois de référence"
                value={p.month >= 1 && p.month <= 12 ? MONTHS[p.month - 1] : '—'}
              />
            </View>

            <Section title="Historique" />
            <View style={styles.grid}>
              <Stat label="Ajouté le" value={fmtDate(p.createdAt)} />
              <Stat label="Modifié le" value={fmtDate(p.updatedAt)} />
            </View>
            <View style={{ height: 8 }} />
          </ScrollView>
        </Pressable>
      </Pressable>
    </Modal>
  );
}

const styles = StyleSheet.create({
  backdrop: { flex: 1, backgroundColor: 'rgba(15,7,24,0.6)', justifyContent: 'flex-end' },
  sheet: {
    borderTopLeftRadius: 26,
    borderTopRightRadius: 26,
    paddingHorizontal: 20,
    paddingBottom: 24,
    maxHeight: '88%',
  },
  handle: {
    alignSelf: 'center',
    width: 40,
    height: 4,
    borderRadius: 2,
    marginVertical: 10,
  },
  headerRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginBottom: 14,
  },
  title: { fontSize: 17, fontWeight: '800' },
  close: { fontSize: 18, padding: 4 },
  head: { flexDirection: 'row', alignItems: 'center', gap: 13, marginBottom: 16 },
  tile: {
    width: 62,
    height: 62,
    borderRadius: 16,
    borderWidth: 1,
    alignItems: 'center',
    justifyContent: 'center',
  },
  tileEmoji: { fontSize: 28 },
  name: { fontSize: 16.5, fontWeight: '800', letterSpacing: -0.2 },
  tags: { flexDirection: 'row', alignItems: 'center', gap: 6, marginTop: 6, flexWrap: 'wrap' },
  tag: { borderRadius: 99, paddingHorizontal: 8, paddingVertical: 3 },
  tagText: { fontSize: 10.5, fontWeight: '700' },
  stars: { fontSize: 11, fontWeight: '700' },
  section: {
    fontSize: 10.5,
    fontWeight: '800',
    letterSpacing: 1,
    textTransform: 'uppercase',
    marginBottom: 7,
    marginTop: 4,
  },
  grid: { flexDirection: 'row', gap: 8, marginBottom: 12 },
  stat: {
    flex: 1,
    borderWidth: 1,
    borderRadius: 13,
    paddingHorizontal: 11,
    paddingVertical: 9,
  },
  statLabel: { fontSize: 10, fontWeight: '700' },
  statValue: {
    fontSize: 13.5,
    fontWeight: '800',
    marginTop: 3,
    fontVariant: ['tabular-nums'],
  },
});
