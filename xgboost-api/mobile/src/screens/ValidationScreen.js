import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  FlatList,
  Linking,
  RefreshControl,
  StyleSheet,
  Text,
  TouchableOpacity,
  View,
} from 'react-native';
import Svg, { Circle } from 'react-native-svg';
import { useAdminPalette } from '../adminTheme';
import { mlApi } from '../api/client';
import { IconBolt, IconCheck, IconClose, IconInbox, IconLink, IconTrend } from '../components/icons';
import { Chip, EmptyState, KpiCard, OfflineBanner } from '../components/ui';
import { DEMO_PENDING } from '../data/demo';
import { confirmAction } from '../utils/confirm';
import { productEmoji } from '../utils/productEmoji';

const FILTERS = [
  { key: 'all', label: 'Tous' },
  { key: 'high', label: 'Score ≥ 75' },
  { key: 'low', label: 'Score < 75' },
];

const POLL_INTERVAL_MS = 8000;
const MAX_ITEMS = 10;
const DISPLAY_WINDOW_DAYS = 7; // fenêtre d'affichage (lecture seule, comme le serveur)

function withinDisplayWindow(item) {
  if (!item.date) return true;
  const age = Date.now() - new Date(item.date).getTime();
  return isNaN(age) ? true : age <= DISPLAY_WINDOW_DAYS * 24 * 60 * 60 * 1000;
}

// Repli démo : même logique de fenêtre/score/plafond que le serveur
function demoItems() {
  return DEMO_PENDING.filter(withinDisplayWindow)
    .map((d) => ({ ...d, hasPrice: false, hasImage: false, recommended: false }))
    .sort((a, b) => (b.score || 0) - (a.score || 0))
    .slice(0, MAX_ITEMS);
}

// Anneau de score (design HNCDCOMMERCE)
function ScoreRing({ score, color, track, ink }) {
  const r = 18;
  const C = 2 * Math.PI * r;
  const frac = Math.max(0, Math.min(1, (score || 0) / 100));
  return (
    <View style={ringStyles.wrap}>
      <Svg width={44} height={44} style={{ transform: [{ rotate: '-90deg' }] }}>
        <Circle cx={22} cy={22} r={r} stroke={track} strokeWidth={4} fill="none" />
        <Circle
          cx={22}
          cy={22}
          r={r}
          stroke={color}
          strokeWidth={4}
          fill="none"
          strokeDasharray={`${frac * C} ${C}`}
          strokeLinecap="round"
        />
      </Svg>
      <View style={ringStyles.center} pointerEvents="none">
        <Text style={[ringStyles.value, { color: ink }]}>{score}</Text>
      </View>
    </View>
  );
}

const ringStyles = StyleSheet.create({
  wrap: { width: 44, height: 44 },
  center: {
    ...StyleSheet.absoluteFillObject,
    alignItems: 'center',
    justifyContent: 'center',
  },
  value: { fontSize: 11.5, fontWeight: '800', fontVariant: ['tabular-nums'] },
});

// File de validation du pipeline LLM scraper — affichage DYNAMIQUE :
// le serveur renvoie les 10 produits les plus importants (score de
// priorité composite), rafraîchis toutes les 8 s sans clignotement.
export default function ValidationScreen({ toast }) {
  const P = useAdminPalette();
  const [items, setItems] = useState([]);
  const [filter, setFilter] = useState('all');
  const [sort, setSort] = useState('prio');
  const [busyId, setBusyId] = useState(null);
  const [loading, setLoading] = useState(false);
  const [offline, setOffline] = useState(false);
  const offlineRef = useRef(false);
  const lastJsonRef = useRef('');

  const load = useCallback(async (showSpinner) => {
    if (showSpinner) setLoading(true);
    try {
      const data = await mlApi.getValidations();
      // Anti-clignotement : ne re-rendre que si les données ont changé
      const json = JSON.stringify(data);
      if (json !== lastJsonRef.current) {
        lastJsonRef.current = json;
        setItems(data || []);
      }
      setOffline(false);
      offlineRef.current = false;
    } catch (e) {
      // API ML injoignable → démo statique (une seule fois, pas à chaque poll)
      if (!offlineRef.current) {
        setItems(demoItems());
        setOffline(true);
        offlineRef.current = true;
        lastJsonRef.current = '';
      }
    }
    if (showSpinner) setLoading(false);
  }, []);

  // Chargement initial + rafraîchissement automatique (dynamique)
  useEffect(() => {
    load(true);
    const timer = setInterval(() => load(false), POLL_INTERVAL_MS);
    return () => clearInterval(timer);
  }, [load]);

  const removeLocally = (id) => {
    lastJsonRef.current = '';
    setItems((prev) => prev.filter((x) => x.id !== id));
  };

  const addToCatalog = async (item) => {
    setBusyId(item.id);
    // Mise à jour optimiste : la carte disparaît immédiatement
    removeLocally(item.id);
    try {
      await mlApi.approveValidation(item.id);
      toast.show(`« ${item.name} » ajouté au catalogue`);
    } catch (e) {
      if (offline) {
        toast.show(`« ${item.name} » ajouté (démo locale)`);
      } else if (e.status === 502) {
        toast.show('Spring Boot injoignable — le produit reviendra dans la liste');
        load(false);
      } else {
        toast.show("Erreur lors de l'ajout au catalogue");
        load(false);
      }
    }
    setBusyId(null);
  };

  const ignore = (item) => {
    confirmAction(
      'Ignorer ce produit ?',
      `« ${item.name} » sera retiré de la file de validation.`,
      'Ignorer',
      async () => {
        removeLocally(item.id);
        try {
          await mlApi.ignoreValidation(item.id);
          toast.show('Produit ignoré');
        } catch (e) {
          toast.show(offline ? 'Produit ignoré (démo locale)' : 'Produit ignoré');
        }
      }
    );
  };

  const openLink = async (url) => {
    if (!url) return;
    const full = /^https?:\/\//i.test(url) ? url : `https://${url}`;
    try {
      await Linking.openURL(full);
    } catch (e) {
      toast.show("Impossible d'ouvrir ce lien");
    }
  };

  let displayed =
    sort === 'prio'
      ? [...items].sort((a, b) => (b.score || 0) - (a.score || 0))
      : [...items].sort((a, b) => new Date(b.date || 0) - new Date(a.date || 0));
  displayed = displayed.filter((i) =>
    filter === 'all' ? true : filter === 'high' ? i.score >= 75 : i.score < 75
  );

  const avgScore = items.length
    ? Math.round(items.reduce((s, i) => s + (i.score || 0), 0) / items.length)
    : 0;
  const nbWithPrice = items.filter((i) => i.hasPrice).length;

  const renderItem = ({ item }) => {
    const scoreColor = item.recommended ? P.ok : item.score >= 40 ? P.warn : P.muted;
    const date = item.date
      ? new Date(item.date).toLocaleDateString('fr-FR', {
          day: 'numeric',
          month: 'short',
          year: 'numeric',
        })
      : '—';
    const domain = (item.url || '').replace(/^https?:\/\/(www\.)?/, '').split('/')[0];

    return (
      <View style={[styles.rowItem, { backgroundColor: P.card, borderColor: P.cardLine }]}>
        <View style={styles.itemHeader}>
          <View
            style={[styles.tile, styles.tileTxt, { backgroundColor: P.field, borderColor: P.cardLine }]}
          >
            <Text style={styles.tileEmoji}>{productEmoji(item.name, item.category)}</Text>
          </View>
          <Text style={[styles.itemName, { color: P.ink }]} numberOfLines={2}>
            {item.name}
          </Text>
          <ScoreRing score={item.score} color={scoreColor} track={P.field} ink={P.ink} />
        </View>

        <View style={styles.metaRow}>
          {item.recommended ? (
            <View style={[styles.tag, { backgroundColor: P.okSoft }]}>
              <View style={[styles.tagDot, { backgroundColor: P.ok }]} />
              <Text style={[styles.tagText, { color: P.ok }]}>RECOMMANDÉ</Text>
            </View>
          ) : (
            <View style={[styles.tag, { backgroundColor: P.warnSoft }]}>
              <View style={[styles.tagDot, { backgroundColor: P.warn }]} />
              <Text style={[styles.tagText, { color: P.warn }]}>À EXAMINER</Text>
            </View>
          )}
          {item.hasPrice && !!item.price && (
            <View style={[styles.tag, { backgroundColor: P.okSoft }]}>
              <Text style={[styles.tagText, { color: P.ok }]}>💰 {item.price}</Text>
            </View>
          )}
          <View style={[styles.tag, { backgroundColor: P.field }]}>
            <Text style={[styles.tagText, { color: P.muted }]}>{item.source || '—'}</Text>
          </View>
          {!!domain && (
            <TouchableOpacity onPress={() => openLink(item.url)} activeOpacity={0.6} hitSlop={6}>
              <View style={styles.linkRow}>
                <IconLink color={P.accent} />
                <Text style={[styles.domain, { color: P.accent }]} numberOfLines={1}>
                  {domain}
                </Text>
              </View>
            </TouchableOpacity>
          )}
          <Text style={[styles.date, { color: P.muted }]}>{date}</Text>
        </View>

        {!!item.triggeredBy && (
          <View style={styles.triggerRow}>
            <IconTrend size={12} color={P.ok} />
            <Text style={[styles.triggerText, { color: P.muted }]}>
              Déclenché par :{' '}
              <Text style={{ fontWeight: '700', color: P.ok }}>{item.triggeredBy}</Text>
            </Text>
          </View>
        )}

        {!!item.recommendation && (
          <View style={[styles.recBox, { backgroundColor: P.field }]}>
            <Text style={[styles.recText, { color: P.muted }]}>{item.recommendation}</Text>
          </View>
        )}

        <View style={styles.actionsRow}>
          <TouchableOpacity
            style={[styles.acceptBtn, { backgroundColor: P.ok }, busyId === item.id && { opacity: 0.5 }]}
            onPress={() => addToCatalog(item)}
            disabled={busyId === item.id}
            activeOpacity={0.8}
          >
            <IconCheck color="#06281A" />
            <Text style={styles.acceptText}>Ajouter au catalogue</Text>
          </TouchableOpacity>
          <TouchableOpacity
            style={[styles.ignoreBtn, { borderColor: P.bad }]}
            onPress={() => ignore(item)}
            activeOpacity={0.7}
          >
            <IconClose size={12} color={P.bad} />
            <Text style={[styles.ignoreText, { color: P.bad }]}>Ignorer</Text>
          </TouchableOpacity>
        </View>
      </View>
    );
  };

  return (
    <View style={{ flex: 1 }}>
      <FlatList
        data={displayed}
        keyExtractor={(item, i) => String(item.id || i)}
        renderItem={renderItem}
        contentContainerStyle={styles.content}
        refreshControl={
          <RefreshControl refreshing={loading} onRefresh={() => load(true)} tintColor={P.accent} />
        }
        ItemSeparatorComponent={() => <View style={{ height: 9 }} />}
        ListHeaderComponent={
          <View style={styles.header}>
            <View style={styles.headRow}>
              <View style={{ flex: 1 }}>
                <Text style={[styles.title, { color: P.ink }]}>Validation</Text>
                <Text style={[styles.sub, { color: P.muted }]}>
                  Produits découverts par le pipeline de scraping
                </Text>
              </View>
              {!offline && (
                <View style={styles.autoChip}>
                  <View style={[styles.led, { backgroundColor: P.ok }]} />
                  <Text style={[styles.autoText, { color: P.muted }]}>Auto · 8 s</Text>
                </View>
              )}
            </View>

            {offline && (
              <OfflineBanner
                onRetry={() => load(true)}
                message="API ML injoignable (port 8001) — lancez uvicorn avec --host 0.0.0.0. Données de démonstration affichées."
              />
            )}

            <View style={styles.kpiRow}>
              <KpiCard
                label="En attente"
                value={items.length}
                icon={<IconInbox size={15} color={P.accentIcon} />}
                soft={P.accentSoft}
              />
              <KpiCard
                label="Avec prix"
                value={nbWithPrice}
                icon={<IconBolt size={15} color={P.tagGrowthInk} />}
                soft={P.tagGrowthBg}
              />
              <KpiCard
                label="Score moyen"
                value={`${avgScore}`}
                icon={<IconTrend size={15} color={P.tagStockInk} />}
                soft={P.tagStockBg}
              />
            </View>

            <View style={styles.toolbar}>
              <View style={styles.chipsRow}>
                {FILTERS.map((f) => (
                  <Chip
                    key={f.key}
                    label={f.label}
                    active={filter === f.key}
                    onPress={() => setFilter(f.key)}
                  />
                ))}
              </View>
              <TouchableOpacity
                style={[styles.sortBtn, { backgroundColor: P.card, borderColor: P.cardLine }]}
                onPress={() => setSort((s) => (s === 'prio' ? 'date' : 'prio'))}
                activeOpacity={0.7}
              >
                <Text style={[styles.sortText, { color: P.ink }]}>
                  {sort === 'prio' ? 'Tri : score' : 'Tri : récents'}
                </Text>
              </TouchableOpacity>
            </View>
          </View>
        }
        ListEmptyComponent={
          <EmptyState
            title="File de validation vide"
            message={
              items.length === 0
                ? 'Tous les produits ont été traités. Les nouveaux candidats du scraper apparaîtront ici automatiquement.'
                : 'Aucun produit dans ce filtre.'
            }
          />
        }
      />
    </View>
  );
}

const styles = StyleSheet.create({
  content: { padding: 16, paddingBottom: 32 },
  header: { gap: 12, marginBottom: 12 },
  headRow: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  title: { fontSize: 21, fontWeight: '800', letterSpacing: -0.3 },
  sub: { fontSize: 12, marginTop: 2 },
  autoChip: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  led: { width: 7, height: 7, borderRadius: 4 },
  autoText: { fontSize: 11, fontWeight: '700' },
  kpiRow: { flexDirection: 'row', gap: 10 },
  toolbar: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  chipsRow: { flexDirection: 'row', flex: 1, flexWrap: 'wrap' },
  sortBtn: {
    borderWidth: 1,
    borderRadius: 11,
    paddingHorizontal: 10,
    paddingVertical: 7,
  },
  sortText: { fontSize: 11, fontWeight: '700' },
  rowItem: {
    borderWidth: 1,
    borderRadius: 15,
    padding: 13,
    gap: 10,
  },
  itemHeader: { flexDirection: 'row', alignItems: 'center', gap: 11 },
  tile: { width: 42, height: 42, borderRadius: 12 },
  tileTxt: { alignItems: 'center', justifyContent: 'center', borderWidth: 1 },
  tileEmoji: { fontSize: 20 },
  itemName: { flex: 1, fontSize: 13.5, fontWeight: '700', lineHeight: 19 },
  metaRow: { flexDirection: 'row', alignItems: 'center', gap: 7, flexWrap: 'wrap' },
  tag: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 5,
    borderRadius: 99,
    paddingHorizontal: 8,
    paddingVertical: 3,
  },
  tagDot: { width: 6, height: 6, borderRadius: 3 },
  tagText: { fontSize: 9.5, fontWeight: '800', letterSpacing: 0.3 },
  linkRow: { flexDirection: 'row', alignItems: 'center', gap: 5, flexShrink: 1 },
  domain: { fontSize: 11, fontWeight: '700', flexShrink: 1, textDecorationLine: 'underline' },
  date: { fontSize: 10.5, fontWeight: '600', marginLeft: 'auto' },
  triggerRow: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  triggerText: { fontSize: 11.5 },
  recBox: { borderRadius: 10, paddingHorizontal: 12, paddingVertical: 10 },
  recText: { fontSize: 12, lineHeight: 18 },
  actionsRow: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  acceptBtn: {
    flex: 1,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 6,
    borderRadius: 13,
    paddingVertical: 10,
  },
  acceptText: { color: '#06281A', fontSize: 12, fontWeight: '800' },
  ignoreBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 5,
    borderRadius: 13,
    borderWidth: 1.5,
    paddingVertical: 9,
    paddingHorizontal: 14,
    backgroundColor: 'transparent',
  },
  ignoreText: { fontSize: 12, fontWeight: '800' },
});
