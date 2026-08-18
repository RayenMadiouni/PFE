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
import { productEmoji } from '../utils/productEmoji';
import { api } from '../api/client';
import AddProductModal from '../components/AddProductModal';
import ProductDetailModal from '../components/ProductDetailModal';
import ProductImage from '../components/ProductImage';
import { IconPlus, IconTrash } from '../components/icons';
import { EmptyState, OfflineBanner, SearchBar } from '../components/ui';
import { confirmAction } from '../utils/confirm';

// Page Produits (admin) — design HNCDCOMMERCE.
// 100 % dynamique : les produits viennent exclusivement de MongoDB
// (via Spring Boot). Aucun repli statique.
export default function ProductsScreen({ toast }) {
  const P = useAdminPalette();
  const [products, setProducts] = useState([]);
  const [query, setQuery] = useState('');
  const [loading, setLoading] = useState(false);
  const [offline, setOffline] = useState(false);
  const [modalVisible, setModalVisible] = useState(false);
  const [selected, setSelected] = useState(null);

  const load = useCallback(async (notify) => {
    setLoading(true);
    try {
      const data = await api.getProducts();
      setProducts([...(data || [])].reverse());
      setOffline(false);
      if (notify) toast.show('Produits actualisés');
    } catch (e) {
      setOffline(true);
      if (notify) toast.show('API Spring Boot injoignable');
    }
    setLoading(false);
  }, [toast]);

  useEffect(() => {
    load(false);
  }, [load]);

  const addProduct = async (payload, resetForm) => {
    if (!payload.name) {
      toast.show('Le nom du produit est requis');
      return;
    }
    try {
      await api.addProduct(payload);
      setModalVisible(false);
      resetForm();
      await load(false);
      toast.show(`Produit « ${payload.name} » ajouté`);
    } catch (e) {
      toast.show("Erreur : Spring Boot injoignable, produit non ajouté");
    }
  };

  const deleteProduct = (p) => {
    confirmAction(
      'Supprimer ce produit ?',
      `« ${p.name} » sera définitivement retiré du catalogue.`,
      'Supprimer',
      async () => {
        try {
          await api.deleteProduct(p.id);
          await load(false);
          toast.show(`Produit « ${p.name} » supprimé`);
        } catch (e) {
          toast.show(`Erreur suppression : ${e.message || 'Spring Boot injoignable'}`);
        }
      }
    );
  };

  const q = query.toLowerCase();
  const filtered = products.filter(
    (p) =>
      (p.name || '').toLowerCase().includes(q) ||
      (p.categoryEnc || '').toLowerCase().includes(q)
  );

  const renderProduct = ({ item: p }) => {
    const growth = p.salesGrowthRate;
    const growthColor = growth > 0 ? P.ok : growth < 0 ? P.bad : P.muted;
    const growthText =
      growth != null ? `${growth > 0 ? '+' : ''}${(growth * 100).toFixed(0)} %` : '—';
    const lowStock = (p.stockQty ?? 99) < 15;

    return (
      <TouchableOpacity
        style={[styles.rowItem, { backgroundColor: P.card, borderColor: P.cardLine }]}
        onPress={() => setSelected(p)}
        activeOpacity={0.7}
      >
        <View style={[styles.tile, styles.tileTxt, { backgroundColor: P.field, borderColor: P.cardLine }]}>
          <Text style={styles.tileEmoji}>{productEmoji(p.name, p.categoryEnc)}</Text>
          <ProductImage uri={p.imageUrl} rounded={12} />
        </View>

        <View style={{ flex: 1, minWidth: 0 }}>
          <Text style={[styles.name, { color: P.ink }]} numberOfLines={1}>
            {p.name || '—'}
          </Text>
          <View style={styles.meta}>
            {!!p.categoryEnc && (
              <View style={[styles.tag, { backgroundColor: P.field }]}>
                <Text style={[styles.tagText, { color: P.muted }]}>{p.categoryEnc}</Text>
              </View>
            )}
            <Text style={[styles.stars, { color: P.accentIcon }]}>
              ★ {p.rating != null ? String(p.rating).replace('.', ',') : '—'}
            </Text>
            <View
              style={[styles.tag, { backgroundColor: lowStock ? P.badSoft : P.okSoft }]}
            >
              <Text style={[styles.tagText, { color: lowStock ? P.bad : P.ok }]}>
                Stock {p.stockQty ?? '—'}
              </Text>
            </View>
          </View>
          <Text style={[styles.sales, { color: P.muted }]}>
            Ventes 30 j : {p.sales30d ?? '—'}
          </Text>
        </View>

        <View style={styles.right}>
          <Text style={[styles.price, { color: P.ink }]}>
            {p.unitPrice != null ? `${p.unitPrice} TND` : '—'}
          </Text>
          <Text style={[styles.growth, { color: growthColor }]}>{growthText}</Text>
        </View>

        <TouchableOpacity onPress={() => deleteProduct(p)} style={styles.iconBtn} hitSlop={8}>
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
        renderItem={renderProduct}
        contentContainerStyle={styles.content}
        refreshControl={
          <RefreshControl refreshing={loading} onRefresh={() => load(false)} tintColor={P.accent} />
        }
        ItemSeparatorComponent={() => <View style={{ height: 9 }} />}
        keyboardShouldPersistTaps="handled"
        ListHeaderComponent={
          <View style={styles.header}>
            <View style={styles.head}>
              <Text style={[styles.title, { color: P.ink }]}>Produits</Text>
              <Text style={[styles.sub, { color: P.muted }]}>
                {filtered.length} {filtered.length > 1 ? 'références' : 'référence'} au catalogue
              </Text>
            </View>
            {offline && (
              <View style={{ marginBottom: 10 }}>
                <OfflineBanner onRetry={() => load(true)} />
              </View>
            )}
            <View style={styles.split}>
              <View style={{ flex: 1 }}>
                <SearchBar
                  value={query}
                  onChangeText={setQuery}
                  placeholder="Rechercher un produit…"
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
            title="Aucun produit trouvé"
            message="Essayez un autre terme de recherche, ou ajoutez un nouveau produit."
          />
        }
      />

      <AddProductModal
        visible={modalVisible}
        onClose={() => setModalVisible(false)}
        onSubmit={addProduct}
      />

      <ProductDetailModal
        visible={!!selected}
        product={selected}
        onClose={() => setSelected(null)}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  content: { padding: 16, paddingBottom: 32 },
  header: { marginBottom: 12 },
  head: { marginBottom: 12 },
  title: { fontSize: 21, fontWeight: '800', letterSpacing: -0.3 },
  sub: { fontSize: 12, marginTop: 2 },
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
  tile: { width: 42, height: 42, borderRadius: 12 },
  tileTxt: {
    alignItems: 'center',
    justifyContent: 'center',
    borderWidth: 1,
  },
  tileEmoji: { fontSize: 20 },
  name: { fontSize: 13.5, fontWeight: '700' },
  meta: { flexDirection: 'row', alignItems: 'center', gap: 6, marginTop: 5, flexWrap: 'wrap' },
  tag: { borderRadius: 99, paddingHorizontal: 8, paddingVertical: 3 },
  tagText: { fontSize: 10.5, fontWeight: '700' },
  stars: { fontSize: 11, fontWeight: '700' },
  sales: { fontSize: 10.5, fontWeight: '600', marginTop: 4 },
  right: { alignItems: 'flex-end' },
  price: { fontSize: 13, fontWeight: '800', fontVariant: ['tabular-nums'] },
  growth: { fontSize: 11, fontWeight: '800', marginTop: 3, fontVariant: ['tabular-nums'] },
  iconBtn: {
    width: 32,
    height: 32,
    borderRadius: 10,
    alignItems: 'center',
    justifyContent: 'center',
  },
});
