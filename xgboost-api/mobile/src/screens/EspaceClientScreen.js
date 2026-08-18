import { StatusBar } from 'expo-status-bar';
import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  Animated,
  Easing,
  FlatList,
  LayoutAnimation,
  Platform,
  RefreshControl,
  SafeAreaView,
  ScrollView,
  StatusBar as RNStatusBar,
  StyleSheet,
  Text,
  TextInput,
  TouchableOpacity,
  UIManager,
  View,
} from 'react-native';
import Svg, { Defs, LinearGradient, Rect, Stop } from 'react-native-svg';
import { api } from '../api/client';
import ChatModal from '../components/ChatModal';
import ProductImage from '../components/ProductImage';
import { IconMoon, IconSun, LogoMark } from '../components/brand';
import { IconCart, IconChat, IconLogout, IconPlus, IconSearch } from '../components/icons';
import { CLIENT_PALETTES } from '../clientTheme';
import { productEmoji } from '../utils/productEmoji';

if (Platform.OS === 'android' && UIManager.setLayoutAnimationEnabledExperimental) {
  UIManager.setLayoutAnimationEnabledExperimental(true);
}

const fmtPrice = (v) => Math.round((v || 0) * 100) / 100;

// Squelettes affichés pendant le tout premier chargement du catalogue
const SKELETONS = Array.from({ length: 6 }, (_, i) => ({ id: `sk-${i}`, skeleton: true }));

// ── Briques d'animation (API Animated native, pas de dépendance) ──────────

// Apparition d'une carte : fondu + glissement vers le haut + léger zoom.
// Montée en cascade grâce au delay ; rejouée quand la carte est remontée
// (changement de catégorie) ou quand elle entre à l'écran au scroll.
function FadeInCard({ delay = 0, style, children }) {
  const anim = useRef(new Animated.Value(0)).current;
  useEffect(() => {
    Animated.timing(anim, {
      toValue: 1,
      duration: 380,
      delay,
      easing: Easing.out(Easing.cubic),
      useNativeDriver: true,
    }).start();
  }, [anim, delay]);
  return (
    <Animated.View
      style={[
        style,
        {
          opacity: anim,
          transform: [
            { translateY: anim.interpolate({ inputRange: [0, 1], outputRange: [22, 0] }) },
            { scale: anim.interpolate({ inputRange: [0, 1], outputRange: [0.96, 1] }) },
          ],
        },
      ]}
    >
      {children}
    </Animated.View>
  );
}

// Bouton avec rebond élastique à l'appui (écrasement puis ressort)
function BouncyButton({ style, onPress, children }) {
  const scale = useRef(new Animated.Value(1)).current;
  const press = () => {
    Animated.sequence([
      Animated.timing(scale, {
        toValue: 0.86,
        duration: 90,
        easing: Easing.out(Easing.quad),
        useNativeDriver: true,
      }),
      Animated.spring(scale, { toValue: 1, speed: 22, bounciness: 15, useNativeDriver: true }),
    ]).start();
    onPress();
  };
  return (
    <Animated.View style={{ transform: [{ scale }] }}>
      <TouchableOpacity style={style} onPress={press} activeOpacity={0.85}>
        {children}
      </TouchableOpacity>
    </Animated.View>
  );
}

// Carte fantôme qui « respire » pendant le chargement initial
function SkeletonCard({ P }) {
  const pulse = useRef(new Animated.Value(0.45)).current;
  useEffect(() => {
    const loop = Animated.loop(
      Animated.sequence([
        Animated.timing(pulse, { toValue: 1, duration: 620, useNativeDriver: true }),
        Animated.timing(pulse, { toValue: 0.45, duration: 620, useNativeDriver: true }),
      ])
    );
    loop.start();
    return () => loop.stop();
  }, [pulse]);
  return (
    <View style={[styles.pCard, { backgroundColor: P.card, borderColor: P.cardLine }]}>
      <Animated.View style={{ opacity: pulse }}>
        <View style={[styles.photo, { backgroundColor: P.field }]} />
        <View style={[styles.skLine, { backgroundColor: P.field, width: '86%' }]} />
        <View style={[styles.skLine, { backgroundColor: P.field, width: '55%' }]} />
        <View style={[styles.skLine, styles.skBtn, { backgroundColor: P.field }]} />
      </Animated.View>
    </View>
  );
}

// Espace Client — design « Boutique HNCDCOMMERCE » (clair azur par défaut,
// mode sombre prune basculable). Catalogue 100 % dynamique depuis MongoDB
// (Spring Boot). Le badge PROMO est dérivé des données : croissance des
// ventes négative (rotation lente → produit mis en avant). Le chatbot
// répond à partir du même catalogue réel.
export default function EspaceClientScreen({ onLogout, toast, userEmail }) {
  const [mode, setMode] = useState('light');
  const P = CLIENT_PALETTES[mode];

  const [products, setProducts] = useState([]);
  const [search, setSearch] = useState('');
  const [cat, setCat] = useState('all');
  const [cart, setCart] = useState(0);
  const [chatOpen, setChatOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [offline, setOffline] = useState(false);
  // Incrémenté à chaque changement de catégorie : les cartes sont remontées
  // (nouvelle clé) et rejouent leur animation d'apparition en cascade.
  const [wave, setWave] = useState(0);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const data = await api.getProducts();
      setProducts(
        (data || []).map((p) => ({
          id: p.id,
          name: p.name,
          cat: p.categoryEnc || 'Autre',
          price: p.unitPrice || 0,
          rating: p.rating,
          stock: p.stockQty ?? 0,
          sales30d: p.sales30d ?? 0,
          promo: (p.salesGrowthRate ?? 0) < -0.05,
          imageUrl: p.imageUrl || null,
        }))
      );
      setOffline(false);
    } catch (e) {
      setOffline(true);
    }
    setLoading(false);
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  // ── Animations globales de l'écran ──
  const headIn = useRef(new Animated.Value(0)).current; // en-tête
  const fabIn = useRef(new Animated.Value(0)).current; // bouton conseiller
  const ping = useRef(new Animated.Value(0)).current; // onde du conseiller
  const cartPop = useRef(new Animated.Value(1)).current; // badge panier

  useEffect(() => {
    Animated.timing(headIn, {
      toValue: 1,
      duration: 420,
      easing: Easing.out(Easing.cubic),
      useNativeDriver: true,
    }).start();
    Animated.spring(fabIn, {
      toValue: 1,
      delay: 380,
      speed: 16,
      bounciness: 12,
      useNativeDriver: true,
    }).start();
    const loop = Animated.loop(
      Animated.sequence([
        Animated.timing(ping, {
          toValue: 1,
          duration: 1400,
          easing: Easing.out(Easing.quad),
          useNativeDriver: true,
        }),
        Animated.delay(600),
        Animated.timing(ping, { toValue: 0, duration: 0, useNativeDriver: true }),
      ])
    );
    loop.start();
    return () => loop.stop();
  }, [headIn, fabIn, ping]);

  useEffect(() => {
    if (cart === 0) return;
    cartPop.setValue(0.3);
    Animated.spring(cartPop, { toValue: 1, speed: 20, bounciness: 16, useNativeDriver: true }).start();
  }, [cart, cartPop]);

  const userName = userEmail ? userEmail.split('@')[0].split(/[._-]/)[0] : 'Client';
  const displayName = userName.charAt(0).toUpperCase() + userName.slice(1);

  const cats = ['all', ...Array.from(new Set(products.map((p) => p.cat)))];

  let list = products;
  if (cat !== 'all') list = list.filter((p) => p.cat === cat);
  const q = search.toLowerCase();
  if (q) list = list.filter((p) => (p.name + ' ' + p.cat).toLowerCase().includes(q));

  const showSkeleton = loading && products.length === 0;

  const selectCat = (c) => {
    setCat(c);
    setWave((w) => w + 1); // rejoue la cascade d'apparition
  };

  const onSearch = (text) => {
    LayoutAnimation.configureNext(LayoutAnimation.Presets.easeInEaseOut);
    setSearch(text);
  };

  const addToCart = (p) => {
    setCart((c) => c + 1);
    toast.show(`« ${p.name} » ajouté au panier`);
  };

  const renderProduct = ({ item: p, index }) => {
    if (p.skeleton) return <SkeletonCard P={P} />;
    return (
      <FadeInCard delay={Math.min(index, 10) * 50} style={styles.cardWrap}>
        <View style={[styles.pCard, { backgroundColor: P.card, borderColor: P.cardLine }]}>
          <View style={[styles.photo, { backgroundColor: P.field }]}>
            <Text style={styles.photoEmoji}>{productEmoji(p.name, p.cat)}</Text>
            <ProductImage uri={p.imageUrl} rounded={13} />
            {/* Halo azur du design */}
            <Svg style={StyleSheet.absoluteFill} pointerEvents="none">
              <Defs>
                <LinearGradient id={`halo-${p.id}`} x1="1" y1="0" x2="0" y2="1">
                  <Stop offset="0" stopColor={P.accent} stopOpacity={0.16} />
                  <Stop offset="0.6" stopColor={P.accent} stopOpacity={0} />
                </LinearGradient>
              </Defs>
              <Rect width="100%" height="100%" fill={`url(#halo-${p.id})`} />
            </Svg>
            <View style={styles.badges}>
              {p.promo ? (
                <View style={[styles.badge, { backgroundColor: P.promo }]}>
                  <Text style={[styles.badgeText, { color: P.promoInk }]}>PROMO</Text>
                </View>
              ) : (
                <View />
              )}
              {p.stock < 15 && (
                <View style={[styles.badge, { backgroundColor: P.bad }]}>
                  <Text style={[styles.badgeText, { color: '#fff' }]}>STOCK LIMITÉ</Text>
                </View>
              )}
            </View>
          </View>

          <Text style={[styles.pName, { color: P.ink }]} numberOfLines={2}>
            {p.name}
          </Text>
          <View style={styles.pMeta}>
            <Text style={[styles.pStars, { color: P.stars }]}>
              ★ {p.rating != null ? String(p.rating).replace('.', ',') : '—'}
            </Text>
            <Text style={[styles.pCat, { color: P.muted }]} numberOfLines={1}>
              · {p.cat}
            </Text>
          </View>
          <View style={styles.priceLine}>
            <Text style={[styles.price, { color: P.ink }]}>
              {fmtPrice(p.price)} <Text style={[styles.priceUnit, { color: P.muted }]}>TND</Text>
            </Text>
          </View>
          <BouncyButton
            style={[styles.addBtn, { backgroundColor: P.accent }]}
            onPress={() => addToCart(p)}
          >
            <IconPlus size={12} color={P.accentInk} />
            <Text style={[styles.addBtnText, { color: P.accentInk }]}>Ajouter</Text>
          </BouncyButton>
        </View>
      </FadeInCard>
    );
  };

  return (
    <SafeAreaView style={[styles.safe, { backgroundColor: P.bg }]}>
      <StatusBar style={mode === 'dark' ? 'light' : 'dark'} />

      {/* En-tête boutique — glisse depuis le haut à l'ouverture */}
      <Animated.View
        style={[
          styles.shopHead,
          {
            opacity: headIn,
            transform: [
              { translateY: headIn.interpolate({ inputRange: [0, 1], outputRange: [-14, 0] }) },
            ],
          },
        ]}
      >
        <View style={styles.row1}>
          <View style={[styles.mark, { backgroundColor: P.bgSoft, borderColor: P.cardLine }]}>
            <LogoMark size={22} />
          </View>
          <View style={{ flex: 1 }}>
            <Text style={[styles.brandTitle, { color: P.ink }]}>HNCD</Text>
            <Text style={[styles.brandSub, { color: P.muted }]}>COMMERCE</Text>
          </View>
          <TouchableOpacity
            style={[styles.headBtn, { backgroundColor: P.bgSoft, borderColor: P.cardLine }]}
            onPress={() => setMode((m) => (m === 'dark' ? 'light' : 'dark'))}
            hitSlop={6}
          >
            {mode === 'dark' ? <IconSun size={15} color={P.muted} /> : <IconMoon size={15} color={P.muted} />}
          </TouchableOpacity>
          <View
            style={[styles.headBtn, { backgroundColor: P.bgSoft, borderColor: P.cardLine }]}
          >
            <IconCart size={17} color={P.muted} />
            {cart > 0 && (
              <Animated.View
                style={[
                  styles.cartBadge,
                  { backgroundColor: P.accent, borderColor: P.bg, transform: [{ scale: cartPop }] },
                ]}
              >
                <Text style={[styles.cartBadgeText, { color: P.accentInk }]}>
                  {cart > 9 ? '9+' : cart}
                </Text>
              </Animated.View>
            )}
          </View>
          <View style={[styles.headBtn, styles.avatar, { backgroundColor: P.accentSoft }]}>
            <Text style={[styles.avatarText, { color: P.accentDeep }]}>
              {displayName.slice(0, 2).toUpperCase()}
            </Text>
          </View>
          <TouchableOpacity
            style={[styles.headBtn, { backgroundColor: P.bgSoft, borderColor: P.cardLine }]}
            onPress={onLogout}
            hitSlop={6}
          >
            <IconLogout size={15} color={P.muted} />
          </TouchableOpacity>
        </View>
        <View
          style={[styles.searchWrap, { backgroundColor: P.bgSoft, borderColor: P.cardLine }]}
        >
          <IconSearch color={P.muted} />
          <TextInput
            style={[styles.searchInput, { color: P.ink }]}
            value={search}
            onChangeText={onSearch}
            placeholder="Rechercher un produit…"
            placeholderTextColor={P.muted}
            autoCorrect={false}
          />
        </View>
      </Animated.View>

      <FlatList
        data={showSkeleton ? SKELETONS : list}
        keyExtractor={(item, i) => `${item.id || i}:${wave}`}
        renderItem={renderProduct}
        numColumns={2}
        columnWrapperStyle={styles.column}
        contentContainerStyle={styles.content}
        keyboardShouldPersistTaps="handled"
        refreshControl={
          <RefreshControl
            refreshing={loading && !showSkeleton}
            onRefresh={load}
            tintColor={P.accent}
          />
        }
        ListHeaderComponent={
          <View>
            <View style={styles.catHead}>
              <Text style={[styles.title, { color: P.ink }]}>Catalogue</Text>
              <Text style={[styles.count, { color: P.muted }]}>
                {showSkeleton
                  ? 'chargement…'
                  : `${list.length} ${list.length > 1 ? 'produits' : 'produit'}`}
              </Text>
            </View>
            {offline && (
              <View
                style={[styles.offline, { backgroundColor: P.warnSoft, borderColor: P.cardLine }]}
              >
                <Text style={[styles.offlineText, { color: P.warn }]}>
                  Boutique indisponible — Spring Boot injoignable (port 8089).
                </Text>
                <TouchableOpacity onPress={load} hitSlop={8}>
                  <Text style={[styles.offlineRetry, { color: P.warn }]}>Réessayer</Text>
                </TouchableOpacity>
              </View>
            )}
            <ScrollView horizontal showsHorizontalScrollIndicator={false} style={styles.cats}>
              {cats.map((c) => {
                const active = cat === c;
                return (
                  <TouchableOpacity
                    key={c}
                    style={[
                      styles.catChip,
                      { backgroundColor: P.bgSoft, borderColor: P.cardLine },
                      active && {
                        backgroundColor: P.accent,
                        borderColor: P.accent,
                        transform: [{ scale: 1.06 }],
                      },
                    ]}
                    onPress={() => selectCat(c)}
                    activeOpacity={0.7}
                  >
                    <Text
                      style={[
                        styles.catChipText,
                        { color: active ? P.accentInk : P.muted },
                      ]}
                    >
                      {c === 'all' ? 'Tout' : c}
                    </Text>
                  </TouchableOpacity>
                );
              })}
            </ScrollView>
          </View>
        }
        ListEmptyComponent={
          <FadeInCard style={styles.state}>
            <Text style={styles.stateEmoji}>{offline ? '🔌' : '🔎'}</Text>
            <Text style={[styles.stateTitle, { color: P.ink }]}>
              {offline ? 'Connexion impossible' : 'Aucun produit trouvé'}
            </Text>
            <Text style={[styles.stateText, { color: P.muted }]}>
              {offline
                ? 'Vérifiez que le backend tourne, puis tirez pour rafraîchir.'
                : 'Essayez un autre terme ou une autre catégorie — ou demandez au conseiller.'}
            </Text>
          </FadeInCard>
        }
      />

      {/* Bouton flottant du conseiller virtuel — pop d'arrivée + onde continue */}
      <Animated.View
        style={[
          styles.fabWrap,
          {
            opacity: fabIn,
            transform: [{ scale: fabIn }],
          },
        ]}
      >
        <Animated.View
          pointerEvents="none"
          style={[
            styles.fabWave,
            {
              backgroundColor: P.accent,
              opacity: ping.interpolate({ inputRange: [0, 0.15, 1], outputRange: [0, 0.35, 0] }),
              transform: [
                { scale: ping.interpolate({ inputRange: [0, 1], outputRange: [0.9, 1.55] }) },
              ],
            },
          ]}
        />
        <TouchableOpacity style={styles.fab} onPress={() => setChatOpen(true)} activeOpacity={0.85}>
          <Svg style={StyleSheet.absoluteFill}>
            <Defs>
              <LinearGradient id="fabgrad" x1="0" y1="0" x2="1" y2="1">
                <Stop offset="0" stopColor="#2B9FE0" />
                <Stop offset="1" stopColor="#1B7BB8" />
              </LinearGradient>
            </Defs>
            <Rect width="100%" height="100%" rx={20} fill="url(#fabgrad)" />
          </Svg>
          <IconChat color="#fff" />
          <View style={[styles.ping, { backgroundColor: P.promo, borderColor: P.bg }]} />
        </TouchableOpacity>
      </Animated.View>

      <ChatModal
        visible={chatOpen}
        onClose={() => setChatOpen(false)}
        userName={displayName}
        products={products}
        palette={P}
      />
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: {
    flex: 1,
    paddingTop: Platform.OS === 'android' ? RNStatusBar.currentHeight : 0,
  },
  shopHead: { paddingHorizontal: 18, paddingTop: 8, paddingBottom: 12 },
  row1: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  mark: {
    width: 36,
    height: 36,
    borderRadius: 12,
    borderWidth: 1,
    alignItems: 'center',
    justifyContent: 'center',
  },
  brandTitle: { fontSize: 14.5, fontWeight: '800', letterSpacing: -0.2, lineHeight: 16 },
  brandSub: { fontSize: 8.5, fontWeight: '700', letterSpacing: 3.2 },
  headBtn: {
    width: 36,
    height: 36,
    borderRadius: 12,
    borderWidth: 1,
    borderColor: 'transparent',
    alignItems: 'center',
    justifyContent: 'center',
  },
  avatar: { borderWidth: 0 },
  avatarText: { fontSize: 11.5, fontWeight: '800' },
  cartBadge: {
    position: 'absolute',
    top: -6,
    right: -6,
    minWidth: 17,
    height: 17,
    borderRadius: 9,
    borderWidth: 2,
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: 3,
  },
  cartBadgeText: { fontSize: 9, fontWeight: '800' },
  searchWrap: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 9,
    borderWidth: 1.5,
    borderRadius: 14,
    paddingHorizontal: 13,
    marginTop: 11,
  },
  searchInput: { flex: 1, paddingVertical: 11, fontSize: 13.5 },
  content: { paddingHorizontal: 18, paddingBottom: 100 },
  column: { gap: 11 },
  catHead: { flexDirection: 'row', alignItems: 'baseline', gap: 8, marginBottom: 10 },
  title: { fontSize: 20, fontWeight: '800', letterSpacing: -0.3 },
  count: { fontSize: 12, fontWeight: '700', fontVariant: ['tabular-nums'] },
  offline: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 9,
    borderWidth: 1,
    borderRadius: 12,
    paddingHorizontal: 13,
    paddingVertical: 10,
    marginBottom: 10,
  },
  offlineText: { flex: 1, fontSize: 11.5, fontWeight: '600', lineHeight: 16 },
  offlineRetry: { fontSize: 11.5, fontWeight: '700', textDecorationLine: 'underline' },
  cats: { marginBottom: 11 },
  catChip: {
    borderWidth: 1,
    borderRadius: 99,
    paddingHorizontal: 14,
    paddingVertical: 8,
    marginRight: 6,
  },
  catChipText: { fontSize: 12, fontWeight: '700' },
  cardWrap: { flex: 1 },
  pCard: {
    flex: 1,
    borderWidth: 1,
    borderRadius: 18,
    padding: 9,
    marginBottom: 11,
    shadowColor: '#0F2740',
    shadowOpacity: 0.07,
    shadowRadius: 10,
    shadowOffset: { width: 0, height: 6 },
    elevation: 2,
  },
  photo: {
    height: 104,
    borderRadius: 13,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: 9,
    overflow: 'hidden',
  },
  photoEmoji: { fontSize: 40 },
  badges: {
    position: 'absolute',
    top: 6,
    left: 6,
    right: 6,
    flexDirection: 'row',
    justifyContent: 'space-between',
  },
  badge: { borderRadius: 7, paddingHorizontal: 7, paddingVertical: 4 },
  badgeText: { fontSize: 8, fontWeight: '800', letterSpacing: 0.5 },
  pName: { fontSize: 12.5, fontWeight: '700', lineHeight: 16, minHeight: 32 },
  pMeta: { flexDirection: 'row', alignItems: 'center', gap: 5, marginTop: 4 },
  pStars: { fontSize: 10.5, fontWeight: '700' },
  pCat: { flex: 1, fontSize: 10.5, fontWeight: '600' },
  priceLine: { flexDirection: 'row', alignItems: 'baseline', gap: 6, marginTop: 7 },
  price: { fontSize: 15, fontWeight: '800', fontVariant: ['tabular-nums'] },
  priceUnit: { fontSize: 9.5, fontWeight: '700' },
  addBtn: {
    marginTop: 8,
    borderRadius: 12,
    paddingVertical: 9,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 6,
  },
  addBtnText: { fontSize: 12, fontWeight: '800' },
  skLine: { height: 11, borderRadius: 6, marginTop: 8 },
  skBtn: { height: 30, borderRadius: 12, marginTop: 12 },
  state: { alignItems: 'center', paddingVertical: 40, paddingHorizontal: 24 },
  stateEmoji: { fontSize: 40, marginBottom: 12 },
  stateTitle: { fontSize: 15, fontWeight: '800', marginBottom: 6 },
  stateText: { fontSize: 12.5, textAlign: 'center', lineHeight: 18 },
  fabWrap: {
    position: 'absolute',
    right: 18,
    bottom: 26,
    width: 58,
    height: 58,
  },
  fabWave: {
    ...StyleSheet.absoluteFillObject,
    borderRadius: 20,
  },
  fab: {
    width: 58,
    height: 58,
    borderRadius: 20,
    alignItems: 'center',
    justifyContent: 'center',
    overflow: 'visible',
    shadowColor: '#2B9FE0',
    shadowOpacity: 0.55,
    shadowRadius: 14,
    shadowOffset: { width: 0, height: 10 },
    elevation: 8,
  },
  ping: {
    position: 'absolute',
    top: -3,
    right: -3,
    width: 13,
    height: 13,
    borderRadius: 7,
    borderWidth: 2.5,
  },
});
