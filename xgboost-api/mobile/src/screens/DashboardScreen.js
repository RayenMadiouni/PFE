import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  Animated,
  RefreshControl,
  ScrollView,
  StyleSheet,
  Text,
  TouchableOpacity,
  View,
} from 'react-native';
import Svg, { Defs, LinearGradient, Rect, Stop } from 'react-native-svg';
import { decisionMeta, useAdminPalette } from '../adminTheme';
import { api } from '../api/client';
import { IconBrain } from '../components/brand';
import DonutChart from '../components/DonutChart';
import { IconBox, IconClock, IconRefresh, IconTag, IconTrend } from '../components/icons';
import { Card, Chip, EmptyState, KpiCard, OfflineBanner } from '../components/ui';
import { DEMO_PREDICTIONS, DEMO_PRODUCTS } from '../data/demo';

const FILTERS = [
  { key: 'all', label: 'Toutes' },
  { key: 'HIGH_SALES_GROWTH', label: 'Croissance' },
  { key: 'INCREASE_STOCK', label: 'Stock' },
  { key: 'PUT_ON_PROMOTION', label: 'Promotion' },
];

// Dashboard admin — design HNCDCOMMERCE (prune/ambre)
export default function DashboardScreen({ toast }) {
  const P = useAdminPalette();
  const DEC = decisionMeta(P);

  const [products, setProducts] = useState([]);
  const [preds, setPreds] = useState([]);
  const [filter, setFilter] = useState('all');
  const [sort, setSort] = useState('date');
  const [loading, setLoading] = useState(false);
  const [running, setRunning] = useState(false);
  const [offline, setOffline] = useState(false);
  const barAnim = useRef(new Animated.Value(0)).current;

  const load = useCallback(async (notify) => {
    setLoading(true);
    try {
      const [prods, predictions] = await Promise.all([api.getProducts(), api.getPredictions()]);
      setProducts(prods || []);
      setPreds(predictions || []);
      setOffline(false);
      if (notify) toast.show('Données actualisées');
    } catch (e) {
      // API injoignable → données statiques de démonstration (comme la maquette)
      setProducts(DEMO_PRODUCTS);
      setPreds(DEMO_PREDICTIONS);
      setOffline(true);
      if (notify) toast.show('API injoignable — données de démonstration');
    }
    setLoading(false);
  }, [toast]);

  useEffect(() => {
    load(false);
  }, [load]);

  // Même logique que le web : relance les prédictions puis recharge
  const refreshAll = async () => {
    setRunning(true);
    barAnim.setValue(0);
    Animated.timing(barAnim, { toValue: 0.9, duration: 2500, useNativeDriver: false }).start();
    try {
      await api.runPredictions();
      toast.show('Prédictions actualisées !');
      await load(false);
    } catch (e) {
      await load(true);
    }
    Animated.timing(barAnim, { toValue: 1, duration: 250, useNativeDriver: false }).start(() =>
      setRunning(false)
    );
  };

  const byDecision = (d) => preds.filter((p) => p.decision === d);
  const count = (d) => byDecision(d).length;
  const avg = (d) => {
    const a = byDecision(d);
    return a.length
      ? Math.round((a.reduce((x, y) => x + (y.confiance || 0), 0) / a.length) * 100)
      : 0;
  };
  const filtered = (filter === 'all' ? [...preds] : preds.filter((p) => p.decision === filter)).sort(
    sort === 'conf'
      ? (a, b) => (b.confiance || 0) - (a.confiance || 0)
      : (a, b) => new Date(b.predictedAt || 0) - new Date(a.predictedAt || 0)
  );

  // « Dernière analyse » = prédiction la plus récente
  const lastTs = preds.reduce((m, p) => {
    const t = p.predictedAt ? new Date(p.predictedAt).getTime() : 0;
    return t > m ? t : m;
  }, 0);
  const lastRun = lastTs
    ? new Date(lastTs).toLocaleString('fr-FR', {
        day: 'numeric',
        month: 'short',
        hour: '2-digit',
        minute: '2-digit',
      })
    : '—';

  return (
    <ScrollView
      style={{ flex: 1 }}
      contentContainerStyle={styles.content}
      refreshControl={
        <RefreshControl refreshing={loading} onRefresh={() => load(false)} tintColor={P.accent} />
      }
    >
      <View style={styles.head}>
        <Text style={[styles.title, { color: P.ink }]}>Dashboard</Text>
        <Text style={[styles.sub, { color: P.muted }]}>Pilotage des recommandations ML</Text>
      </View>

      {offline && (
        <View style={{ marginBottom: 12 }}>
          <OfflineBanner onRetry={() => load(true)} />
        </View>
      )}

      {/* Moteur de recommandations */}
      <View style={[styles.mlCard, { backgroundColor: P.card, borderColor: P.cardLine }]}>
        <Svg height={3} width="100%" style={styles.mlStrip}>
          <Defs>
            <LinearGradient id="mlgrad" x1="0" y1="0" x2="1" y2="0">
              <Stop offset="0" stopColor={P.catGrowth} />
              <Stop offset="0.5" stopColor={P.accent} />
              <Stop offset="1" stopColor={P.catPromo} />
            </LinearGradient>
          </Defs>
          <Rect width="100%" height="3" fill="url(#mlgrad)" />
        </Svg>
        <View style={styles.mlTop}>
          <View style={[styles.mlIc, { backgroundColor: P.accentSoft }]}>
            <IconBrain color={P.accentIcon} />
          </View>
          <View style={{ flex: 1 }}>
            <Text style={[styles.mlName, { color: P.ink }]}>Moteur de recommandations</Text>
            <Text style={[styles.mlSub, { color: P.muted }]}>Dernière analyse : {lastRun}</Text>
          </View>
          <TouchableOpacity
            style={[styles.mlBtn, { backgroundColor: P.accent }, running && { opacity: 0.55 }]}
            onPress={refreshAll}
            disabled={running}
            activeOpacity={0.85}
          >
            <IconRefresh color={P.accentInk} />
            <Text style={[styles.mlBtnText, { color: P.accentInk }]}>
              {running ? 'En cours…' : 'Relancer'}
            </Text>
          </TouchableOpacity>
        </View>
        {running && (
          <View style={styles.mlProgress}>
            <View style={[styles.mlTrack, { backgroundColor: P.field }]}>
              <Animated.View
                style={{
                  height: 6,
                  borderRadius: 3,
                  backgroundColor: P.accent,
                  width: barAnim.interpolate({ inputRange: [0, 1], outputRange: ['0%', '100%'] }),
                }}
              />
            </View>
            <Text style={[styles.mlStep, { color: P.muted }]}>
              Calcul des prédictions XGBoost…
            </Text>
          </View>
        )}
      </View>

      {/* KPI 2×2 */}
      <View style={styles.kpiRow}>
        <KpiCard
          label="Produits au catalogue"
          value={products.length}
          icon={<IconBox size={15} color={P.accentIcon} />}
          soft={P.accentSoft}
        />
        <KpiCard
          label="En forte croissance"
          value={count('HIGH_SALES_GROWTH')}
          icon={<IconTrend size={15} color={P.tagGrowthInk} />}
          soft={P.tagGrowthBg}
        />
      </View>
      <View style={styles.kpiRow}>
        <KpiCard
          label="À réapprovisionner"
          value={count('INCREASE_STOCK')}
          icon={<IconClock size={15} color={P.tagStockInk} />}
          soft={P.tagStockBg}
        />
        <KpiCard
          label="À mettre en promotion"
          value={count('PUT_ON_PROMOTION')}
          icon={<IconTag size={15} color={P.tagPromoInk} />}
          soft={P.tagPromoBg}
        />
      </View>

      <Card style={styles.card}>
        <Text style={[styles.cardTitle, { color: P.muted }]}>Répartition des recommandations</Text>
        <DonutChart
          segments={Object.entries(DEC).map(([key, meta]) => ({
            value: count(key),
            color: meta.color,
            label: meta.label,
          }))}
        />
      </Card>

      <Card style={styles.card}>
        <Text style={[styles.cardTitle, { color: P.muted }]}>Confiance moyenne du modèle</Text>
        {Object.entries(DEC).map(([key, meta]) => (
          <View key={key} style={styles.meterRow}>
            <Text style={[styles.meterLabel, { color: P.ink }]}>{meta.label}</Text>
            <View style={[styles.meterTrack, { backgroundColor: P.field }]}>
              <View
                style={[styles.meterFill, { width: `${avg(key)}%`, backgroundColor: meta.color }]}
              />
            </View>
            <Text style={[styles.meterValue, { color: P.ink }]}>{avg(key)} %</Text>
          </View>
        ))}
      </Card>

      <Card style={styles.card}>
        <Text style={[styles.cardTitle, { color: P.muted }]}>Prédictions du modèle</Text>
        <View style={styles.toolbar}>
          <ScrollView horizontal showsHorizontalScrollIndicator={false} style={{ flexGrow: 1 }}>
            {FILTERS.map((f) => (
              <Chip
                key={f.key}
                label={f.label}
                active={filter === f.key}
                onPress={() => setFilter(f.key)}
              />
            ))}
          </ScrollView>
          <TouchableOpacity
            style={[styles.sortBtn, { backgroundColor: P.card, borderColor: P.cardLine }]}
            onPress={() => setSort((s) => (s === 'conf' ? 'date' : 'conf'))}
            activeOpacity={0.7}
          >
            <Text style={[styles.sortText, { color: P.ink }]}>
              {sort === 'conf' ? 'Tri : confiance' : 'Tri : récence'}
            </Text>
          </TouchableOpacity>
        </View>

        {filtered.length === 0 ? (
          <EmptyState
            title="Aucune prédiction dans ce filtre"
            message="Changez de filtre ou relancez le moteur de recommandations."
          />
        ) : (
          <View style={{ gap: 9 }}>
            {filtered.map((p, i) => {
              const meta = DEC[p.decision] || {};
              const conf = Math.round((p.confiance || 0) * 100);
              const date = p.predictedAt
                ? new Date(p.predictedAt).toLocaleDateString('fr-FR', {
                    day: 'numeric',
                    month: 'short',
                    year: 'numeric',
                  })
                : '—';
              return (
                <View
                  key={p.id || i}
                  style={[styles.rowItem, { backgroundColor: P.bg, borderColor: P.cardLine }]}
                >
                  <View style={{ flex: 1, minWidth: 0 }}>
                    <Text style={[styles.rowName, { color: P.ink }]} numberOfLines={1}>
                      {p.productName || '—'}
                    </Text>
                    <View style={styles.rowMeta}>
                      <View style={[styles.tag, { backgroundColor: meta.soft || P.field }]}>
                        <View style={[styles.tagDot, { backgroundColor: meta.color || P.muted }]} />
                        <Text style={[styles.tagText, { color: meta.ink || P.muted }]}>
                          {meta.label || p.decision}
                        </Text>
                      </View>
                    </View>
                    {!!p.recommandation && (
                      <Text style={[styles.rowRec, { color: P.muted }]}>{p.recommandation}</Text>
                    )}
                  </View>
                  <View style={styles.rowRight}>
                    <Text style={[styles.rowConf, { color: P.ink }]}>{conf} %</Text>
                    <Text style={[styles.rowWhen, { color: P.muted }]}>{date}</Text>
                  </View>
                </View>
              );
            })}
          </View>
        )}
      </Card>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  content: { padding: 16, paddingBottom: 32 },
  head: { marginBottom: 14 },
  title: { fontSize: 21, fontWeight: '800', letterSpacing: -0.3 },
  sub: { fontSize: 12, marginTop: 2 },
  mlCard: {
    borderWidth: 1,
    borderRadius: 18,
    marginBottom: 12,
    overflow: 'hidden',
  },
  mlStrip: { position: 'absolute', top: 0, left: 0, right: 0 },
  mlTop: { flexDirection: 'row', alignItems: 'center', gap: 11, padding: 15 },
  mlIc: {
    width: 40,
    height: 40,
    borderRadius: 13,
    alignItems: 'center',
    justifyContent: 'center',
  },
  mlName: { fontSize: 14, fontWeight: '800' },
  mlSub: { fontSize: 11, fontWeight: '600', marginTop: 2 },
  mlBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 7,
    borderRadius: 13,
    paddingHorizontal: 14,
    paddingVertical: 10,
  },
  mlBtnText: { fontSize: 12.5, fontWeight: '800' },
  mlProgress: { paddingHorizontal: 15, paddingBottom: 15 },
  mlTrack: { height: 6, borderRadius: 3, overflow: 'hidden' },
  mlStep: { fontSize: 11, fontWeight: '700', marginTop: 7 },
  kpiRow: { flexDirection: 'row', gap: 10, marginBottom: 10 },
  card: { marginBottom: 12 },
  cardTitle: {
    fontSize: 12,
    fontWeight: '800',
    letterSpacing: 1,
    textTransform: 'uppercase',
    marginBottom: 12,
  },
  meterRow: { flexDirection: 'row', alignItems: 'center', gap: 10, marginBottom: 11 },
  meterLabel: { width: 88, fontSize: 12.5, fontWeight: '600' },
  meterTrack: { flex: 1, height: 8, borderRadius: 4, overflow: 'hidden' },
  meterFill: { height: 8, borderRadius: 4 },
  meterValue: {
    width: 44,
    textAlign: 'right',
    fontSize: 12.5,
    fontWeight: '800',
    fontVariant: ['tabular-nums'],
  },
  toolbar: { flexDirection: 'row', alignItems: 'center', gap: 8, marginBottom: 11 },
  sortBtn: {
    borderWidth: 1,
    borderRadius: 11,
    paddingHorizontal: 10,
    paddingVertical: 7,
  },
  sortText: { fontSize: 11, fontWeight: '700' },
  rowItem: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 11,
    borderWidth: 1,
    borderRadius: 15,
    paddingHorizontal: 13,
    paddingVertical: 11,
  },
  rowName: { fontSize: 13.5, fontWeight: '700' },
  rowMeta: { flexDirection: 'row', alignItems: 'center', gap: 6, marginTop: 5 },
  tag: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 5,
    borderRadius: 99,
    paddingHorizontal: 8,
    paddingVertical: 3,
  },
  tagDot: { width: 6, height: 6, borderRadius: 3 },
  tagText: { fontSize: 10.5, fontWeight: '700' },
  rowRec: { fontSize: 11.5, lineHeight: 16, marginTop: 5 },
  rowRight: { alignItems: 'flex-end' },
  rowConf: { fontSize: 15, fontWeight: '800', fontVariant: ['tabular-nums'] },
  rowWhen: { fontSize: 10.5, fontWeight: '600', marginTop: 3 },
});
