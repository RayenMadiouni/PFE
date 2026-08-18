import React, { useCallback, useEffect, useState } from 'react';
import {
  FlatList,
  RefreshControl,
  StyleSheet,
  Text,
  TouchableOpacity,
  View,
} from 'react-native';
import { useAdminPalette } from '../adminTheme';
import { api } from '../api/client';
import AddClientModal from '../components/AddClientModal';
import ClientDetailModal from '../components/ClientDetailModal';
import { IconPlus, IconTrash } from '../components/icons';
import { Card, EmptyState, OfflineBanner, SearchBar } from '../components/ui';
import { confirmAction } from '../utils/confirm';

// Page Clients (admin) — design HNCDCOMMERCE.
// 100 % dynamique : les clients viennent exclusivement de MongoDB
// (via Spring Boot). Aucun repli statique.
export default function ClientsScreen({ toast }) {
  const P = useAdminPalette();
  const [clients, setClients] = useState([]);
  const [query, setQuery] = useState('');
  const [loading, setLoading] = useState(false);
  const [offline, setOffline] = useState(false);
  const [modalVisible, setModalVisible] = useState(false);
  const [selected, setSelected] = useState(null);

  const load = useCallback(async (notify) => {
    setLoading(true);
    try {
      const data = await api.getClients();
      setClients([...(data || [])].reverse());
      setOffline(false);
      if (notify) toast.show('Clients actualisés');
    } catch (e) {
      setOffline(true);
      if (notify) toast.show('API Spring Boot injoignable');
    }
    setLoading(false);
  }, [toast]);

  useEffect(() => {
    load(false);
  }, [load]);

  const addClient = async (payload, resetForm) => {
    if (!payload.name) {
      toast.show('Le nom du client est requis');
      return;
    }
    try {
      await api.addClient(payload);
      setModalVisible(false);
      resetForm();
      await load(false);
      toast.show(`Client « ${payload.name} » ajouté`);
    } catch (e) {
      toast.show("Erreur : Spring Boot injoignable, client non ajouté");
    }
  };

  const deleteClient = (c) => {
    confirmAction(
      'Supprimer ce client ?',
      `« ${c.name} » sera définitivement retiré de la base clients.`,
      'Supprimer',
      async () => {
        try {
          await api.deleteClient(c.id);
          await load(false);
          toast.show(`Client « ${c.name} » supprimé`);
        } catch (e) {
          toast.show(`Erreur suppression : ${e.message || 'Spring Boot injoignable'}`);
        }
      }
    );
  };

  const q = query.toLowerCase();
  const filtered = clients.filter(
    (c) =>
      (c.name || '').toLowerCase().includes(q) ||
      (c.email || '').toLowerCase().includes(q) ||
      (c.region || '').toLowerCase().includes(q) ||
      (c.segment || '').toLowerCase().includes(q)
  );
  const b2c = clients.filter((c) => c.segment === 'B2C').length;
  const b2b = clients.length - b2c;

  const renderClient = ({ item: c }) => {
    const initials = (c.name || '?')
      .split(/\s+/)
      .slice(0, 2)
      .map((x) => x[0])
      .join('')
      .toUpperCase();
    const isB2b = c.segment === 'B2B';

    return (
      <TouchableOpacity
        style={[styles.rowItem, { backgroundColor: P.card, borderColor: P.cardLine }]}
        onPress={() => setSelected(c)}
        activeOpacity={0.7}
      >
        <View style={[styles.tile, { backgroundColor: P.field, borderColor: P.cardLine }]}>
          <Text style={[styles.tileText, { color: P.accentIcon }]}>{initials}</Text>
        </View>

        <View style={{ flex: 1, minWidth: 0 }}>
          <Text style={[styles.name, { color: P.ink }]} numberOfLines={1}>
            {c.name || '—'}
          </Text>
          {!!c.email && (
            <Text style={[styles.email, { color: P.muted }]} numberOfLines={1}>
              {c.email}
            </Text>
          )}
          <View style={styles.meta}>
            <View
              style={[styles.tag, { backgroundColor: isB2b ? P.tagStockBg : P.tagGrowthBg }]}
            >
              <Text style={[styles.tagText, { color: isB2b ? P.tagStockInk : P.tagGrowthInk }]}>
                {c.segment || '—'}
              </Text>
            </View>
            {!!c.region && <Text style={[styles.metaText, { color: P.muted }]}>📍 {c.region}</Text>}
            {!!c.phone && <Text style={[styles.metaText, { color: P.muted }]}>{c.phone}</Text>}
          </View>
        </View>

        <View style={styles.right}>
          <Text style={[styles.purchases, { color: P.ink }]}>{c.totalPurchases ?? 0}</Text>
          <Text style={[styles.purchasesLabel, { color: P.muted }]}>achats</Text>
        </View>

        <TouchableOpacity onPress={() => deleteClient(c)} style={styles.iconBtn} hitSlop={8}>
          <IconTrash color={P.muted} />
        </TouchableOpacity>
      </TouchableOpacity>
    );
  };

  return (
    <View style={{ flex: 1 }}>
      <FlatList
        data={filtered}
        keyExtractor={(item, i) => String(item.id || i)}
        renderItem={renderClient}
        contentContainerStyle={styles.content}
        refreshControl={
          <RefreshControl refreshing={loading} onRefresh={() => load(true)} tintColor={P.accent} />
        }
        ItemSeparatorComponent={() => <View style={{ height: 9 }} />}
        keyboardShouldPersistTaps="handled"
        ListHeaderComponent={
          <View style={styles.header}>
            <View style={styles.head}>
              <Text style={[styles.title, { color: P.ink }]}>Clients</Text>
              <Text style={[styles.sub, { color: P.muted }]}>Base clients de la plateforme</Text>
            </View>

            {offline && <OfflineBanner onRetry={() => load(true)} />}

            <Card style={styles.repCard}>
              <Text style={[styles.cardTitle, { color: P.muted }]}>Répartition</Text>
              <View style={styles.totalRow}>
                <Text style={[styles.totalNum, { color: P.ink }]}>{clients.length}</Text>
                <Text style={[styles.totalLabel, { color: P.muted }]}>
                  {clients.length > 1 ? 'clients au total' : 'client au total'}
                </Text>
              </View>
              {clients.length > 0 && (
                <View style={styles.segBar}>
                  {b2c > 0 && (
                    <View style={{ flex: b2c, backgroundColor: P.catGrowth, height: 10 }} />
                  )}
                  {b2b > 0 && (
                    <View style={{ flex: b2b, backgroundColor: P.accent, height: 10 }} />
                  )}
                </View>
              )}
              <View style={styles.segLeg}>
                <View style={styles.segLegItem}>
                  <View style={[styles.segDot, { backgroundColor: P.catGrowth }]} />
                  <Text style={[styles.segLegText, { color: P.muted }]}>
                    B2C <Text style={{ color: P.ink, fontWeight: '800' }}>{b2c}</Text>
                  </Text>
                </View>
                <View style={styles.segLegItem}>
                  <View style={[styles.segDot, { backgroundColor: P.accent }]} />
                  <Text style={[styles.segLegText, { color: P.muted }]}>
                    B2B <Text style={{ color: P.ink, fontWeight: '800' }}>{b2b}</Text>
                  </Text>
                </View>
              </View>
            </Card>

            <View style={styles.split}>
              <View style={{ flex: 1 }}>
                <SearchBar
                  value={query}
                  onChangeText={setQuery}
                  placeholder="Rechercher un client…"
                />
              </View>
              <TouchableOpacity
                style={[styles.addBtn, { backgroundColor: P.accent, shadowColor: P.accent }]}
                onPress={() => setModalVisible(true)}
                activeOpacity={0.8}
              >
                <IconPlus size={13} color={P.accentInk} />
                <Text style={[styles.addText, { color: P.accentInk }]}>Ajouter</Text>
              </TouchableOpacity>
            </View>
          </View>
        }
        ListEmptyComponent={
          <EmptyState
            title={offline ? 'Connexion impossible' : 'Aucun client trouvé'}
            message={
              offline
                ? 'Vérifiez que Spring Boot tourne sur le port 8089, puis tirez pour rafraîchir.'
                : 'Essayez un autre terme de recherche, ou ajoutez un nouveau client.'
            }
          />
        }
      />

      <AddClientModal
        visible={modalVisible}
        onClose={() => setModalVisible(false)}
        onSubmit={addClient}
      />

      <ClientDetailModal
        visible={!!selected}
        client={selected}
        onClose={() => setSelected(null)}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  content: { padding: 16, paddingBottom: 32 },
  header: { gap: 12, marginBottom: 12 },
  head: {},
  title: { fontSize: 21, fontWeight: '800', letterSpacing: -0.3 },
  sub: { fontSize: 12, marginTop: 2 },
  repCard: {},
  cardTitle: {
    fontSize: 12,
    fontWeight: '800',
    letterSpacing: 1,
    textTransform: 'uppercase',
    marginBottom: 10,
  },
  totalRow: { flexDirection: 'row', alignItems: 'baseline', gap: 8 },
  totalNum: { fontSize: 26, fontWeight: '800', fontVariant: ['tabular-nums'] },
  totalLabel: { fontSize: 12, fontWeight: '600' },
  segBar: {
    flexDirection: 'row',
    height: 10,
    borderRadius: 5,
    overflow: 'hidden',
    gap: 2,
    marginTop: 10,
  },
  segLeg: { flexDirection: 'row', gap: 16, marginTop: 9 },
  segLegItem: { flexDirection: 'row', alignItems: 'center', gap: 5 },
  segDot: { width: 8, height: 8, borderRadius: 3 },
  segLegText: { fontSize: 12, fontWeight: '600' },
  split: { flexDirection: 'row', gap: 10, alignItems: 'stretch' },
  addBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 6,
    borderRadius: 13,
    paddingHorizontal: 15,
    shadowOpacity: 0.4,
    shadowRadius: 9,
    shadowOffset: { width: 0, height: 6 },
    elevation: 4,
  },
  addText: { fontSize: 12.5, fontWeight: '800' },
  rowItem: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 11,
    borderWidth: 1,
    borderRadius: 15,
    paddingHorizontal: 13,
    paddingVertical: 11,
  },
  tile: {
    width: 42,
    height: 42,
    borderRadius: 12,
    borderWidth: 1,
    alignItems: 'center',
    justifyContent: 'center',
  },
  tileText: { fontSize: 13, fontWeight: '800' },
  name: { fontSize: 13.5, fontWeight: '700' },
  email: { fontSize: 11, marginTop: 2 },
  meta: { flexDirection: 'row', alignItems: 'center', gap: 7, marginTop: 5, flexWrap: 'wrap' },
  tag: { borderRadius: 99, paddingHorizontal: 8, paddingVertical: 3 },
  tagText: { fontSize: 10.5, fontWeight: '700' },
  metaText: { fontSize: 10.5, fontWeight: '600' },
  right: { alignItems: 'flex-end' },
  purchases: { fontSize: 15, fontWeight: '800', fontVariant: ['tabular-nums'] },
  purchasesLabel: { fontSize: 9.5, fontWeight: '700', textTransform: 'uppercase', letterSpacing: 0.3 },
  iconBtn: {
    width: 32,
    height: 32,
    borderRadius: 10,
    alignItems: 'center',
    justifyContent: 'center',
  },
});
