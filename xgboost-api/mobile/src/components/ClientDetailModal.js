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

const fmtDate = (v) => {
  if (!v) return '—';
  // LocalDateTime Jackson : soit ISO "2026-08-18T10:30:00", soit tableau [y,m,d,...]
  const d = Array.isArray(v) ? new Date(v[0], v[1] - 1, v[2]) : new Date(v);
  if (isNaN(d)) return '—';
  return d.toLocaleDateString('fr-FR', { day: 'numeric', month: 'long', year: 'numeric' });
};

// Fiche détaillée d'un client — ouverte au tap sur une carte de la liste admin.
export default function ClientDetailModal({ visible, client: c, onClose }) {
  const P = useAdminPalette();
  if (!c) return null;

  const initials = (c.name || '?')
    .split(/\s+/)
    .slice(0, 2)
    .map((x) => x[0])
    .join('')
    .toUpperCase();
  const isB2b = c.segment === 'B2B';

  const Row = ({ label, value }) => (
    <View style={[styles.row, { borderColor: P.cardLine }]}>
      <Text style={[styles.rowLabel, { color: P.muted }]}>{label}</Text>
      <Text style={[styles.rowValue, { color: P.ink }]} numberOfLines={2}>
        {value || '—'}
      </Text>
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
            <Text style={[styles.title, { color: P.ink }]}>Détails du client</Text>
            <TouchableOpacity onPress={onClose} hitSlop={12}>
              <Text style={[styles.close, { color: P.muted }]}>✕</Text>
            </TouchableOpacity>
          </View>

          <ScrollView showsVerticalScrollIndicator={false}>
            {/* En-tête : initiales + nom + tags */}
            <View style={styles.head}>
              <View style={[styles.tile, { backgroundColor: P.field, borderColor: P.cardLine }]}>
                <Text style={[styles.tileText, { color: P.accentIcon }]}>{initials}</Text>
              </View>
              <View style={{ flex: 1, minWidth: 0 }}>
                <Text style={[styles.name, { color: P.ink }]}>{c.name || '—'}</Text>
                <View style={styles.tags}>
                  <View
                    style={[styles.tag, { backgroundColor: isB2b ? P.tagStockBg : P.tagGrowthBg }]}
                  >
                    <Text
                      style={[styles.tagText, { color: isB2b ? P.tagStockInk : P.tagGrowthInk }]}
                    >
                      {c.segment || '—'}
                    </Text>
                  </View>
                  <View style={[styles.tag, { backgroundColor: P.field }]}>
                    <Text style={[styles.tagText, { color: P.muted }]}>
                      {c.customerType === 'returning' ? 'Client fidèle' : 'Nouveau client'}
                    </Text>
                  </View>
                </View>
              </View>
            </View>

            {/* Achats en avant */}
            <View style={[styles.highlight, { backgroundColor: P.card, borderColor: P.cardLine }]}>
              <Text style={[styles.highlightNum, { color: P.ink }]}>
                {c.totalPurchases ?? 0}
              </Text>
              <Text style={[styles.highlightLabel, { color: P.muted }]}>
                {(c.totalPurchases ?? 0) > 1 ? 'achats au total' : 'achat au total'}
              </Text>
            </View>

            <Section title="Coordonnées" />
            <View style={[styles.card, { backgroundColor: P.card, borderColor: P.cardLine }]}>
              <Row label="Email" value={c.email} />
              <Row label="Téléphone" value={c.phone} />
              <Row label="Région" value={c.region ? `📍 ${c.region}` : null} />
            </View>

            <Section title="Historique" />
            <View style={[styles.card, { backgroundColor: P.card, borderColor: P.cardLine }]}>
              <Row label="Client depuis" value={fmtDate(c.createdAt)} />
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
  head: { flexDirection: 'row', alignItems: 'center', gap: 13, marginBottom: 14 },
  tile: {
    width: 62,
    height: 62,
    borderRadius: 16,
    borderWidth: 1,
    alignItems: 'center',
    justifyContent: 'center',
  },
  tileText: { fontSize: 19, fontWeight: '800' },
  name: { fontSize: 16.5, fontWeight: '800', letterSpacing: -0.2 },
  tags: { flexDirection: 'row', alignItems: 'center', gap: 6, marginTop: 6, flexWrap: 'wrap' },
  tag: { borderRadius: 99, paddingHorizontal: 8, paddingVertical: 3 },
  tagText: { fontSize: 10.5, fontWeight: '700' },
  highlight: {
    borderWidth: 1,
    borderRadius: 15,
    paddingHorizontal: 14,
    paddingVertical: 12,
    flexDirection: 'row',
    alignItems: 'baseline',
    gap: 8,
    marginBottom: 14,
  },
  highlightNum: { fontSize: 24, fontWeight: '800', fontVariant: ['tabular-nums'] },
  highlightLabel: { fontSize: 12, fontWeight: '600' },
  section: {
    fontSize: 10.5,
    fontWeight: '800',
    letterSpacing: 1,
    textTransform: 'uppercase',
    marginBottom: 7,
    marginTop: 4,
  },
  card: {
    borderWidth: 1,
    borderRadius: 15,
    paddingHorizontal: 14,
    marginBottom: 12,
  },
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: 12,
    paddingVertical: 11,
    borderBottomWidth: StyleSheet.hairlineWidth,
  },
  rowLabel: { fontSize: 11.5, fontWeight: '700' },
  rowValue: { fontSize: 12.5, fontWeight: '700', flexShrink: 1, textAlign: 'right' },
});
