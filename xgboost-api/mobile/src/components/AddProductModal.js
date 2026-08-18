import React, { useState } from 'react';
import {
  ActivityIndicator,
  Image,
  KeyboardAvoidingView,
  Modal,
  Platform,
  ScrollView,
  StyleSheet,
  Text,
  TouchableOpacity,
  View,
} from 'react-native';
import { ImageManipulator, SaveFormat } from 'expo-image-manipulator';
import * as ImagePicker from 'expo-image-picker';
import { useAdminPalette } from '../adminTheme';
import { mlApi } from '../api/client';
import { CAT_COLORS, colors } from '../theme';
import { Field, PrimaryButton, SegmentPicker } from './ui';

const SEASONS = [
  { value: 'summer', label: 'Été' },
  { value: 'winter', label: 'Hiver' },
  { value: 'spring', label: 'Printemps' },
  { value: 'fall', label: 'Automne' },
];

const CATEGORIES = Object.keys(CAT_COLORS);

const EMPTY = {
  name: '',
  categoryEnc: 'Épicerie',
  seasonEnc: 'summer',
  unitPrice: '',
  costPrice: '',
  stockQty: '',
  daysOfStockRemaining: '',
  sales7d: '',
  sales30d: '',
  sales90d: '',
  rating: '',
  reviewCount: '',
  month: '',
  marginPct: '',
  salesGrowthRate: '',
};

// Libellés français des champs que le modèle vision peut extraire
const AI_FIELD_LABELS = {
  name: 'Nom du produit',
  categoryEnc: 'Catégorie',
  seasonEnc: 'Saisonnalité',
  unitPrice: 'Prix de vente',
};

// Formulaire d'ajout — construit exactement le même payload que le web (products.js)
export default function AddProductModal({ visible, onClose, onSubmit }) {
  const P = useAdminPalette();
  const [f, setF] = useState(EMPTY);
  const set = (key) => (value) => setF((prev) => ({ ...prev, [key]: value }));

  // —— Pré-remplissage par IA à partir d'une photo ————————————————
  const [photo, setPhoto] = useState(null);
  const [ai, setAi] = useState({ state: 'idle' }); // idle | loading | done | error

  const pickAndAnalyze = async (fromCamera) => {
    try {
      if (fromCamera) {
        const perm = await ImagePicker.requestCameraPermissionsAsync();
        if (!perm.granted) {
          setAi({ state: 'error', message: 'Accès à la caméra refusé.' });
          return;
        }
      }
      const opts = { mediaTypes: ['images'], quality: 0.8 };
      const res = fromCamera
        ? await ImagePicker.launchCameraAsync(opts)
        : await ImagePicker.launchImageLibraryAsync(opts);
      if (res.canceled || !res.assets?.length) return;

      const asset = res.assets[0];
      setPhoto(asset.uri);
      setAi({ state: 'loading' });

      // Redimensionne à 1024 px max : payload léger, sous la limite Groq (4 Mo)
      const ctx = ImageManipulator.manipulate(asset.uri);
      const rendered = await (asset.width > 1024 ? ctx.resize({ width: 1024 }) : ctx).renderAsync();
      const jpeg = await rendered.saveAsync({
        format: SaveFormat.JPEG,
        compress: 0.7,
        base64: true,
      });

      const out = await mlApi.extractProductFromImage(jpeg.base64);
      if (!out?.isProduct) {
        setAi({ state: 'done', isProduct: false, missing: [] });
        return;
      }
      const v = out.fields || {};
      // Seuls les champs réellement extraits sont remplis — jamais inventés
      setF((prev) => ({
        ...prev,
        ...(v.name ? { name: v.name } : null),
        ...(v.categoryEnc ? { categoryEnc: v.categoryEnc } : null),
        ...(v.seasonEnc ? { seasonEnc: v.seasonEnc } : null),
        ...(v.unitPrice != null ? { unitPrice: String(v.unitPrice) } : null),
      }));
      setAi({ state: 'done', isProduct: true, missing: out.missing || [] });
    } catch (e) {
      setAi({
        state: 'error',
        message: "Analyse impossible — vérifiez que l'API ML (port 8001) est lancée.",
      });
    }
  };

  const submit = () => {
    const payload = {
      name: f.name,
      categoryEnc: f.categoryEnc,
      seasonEnc: f.seasonEnc,
      unitPrice: parseFloat(f.unitPrice) || 0,
      costPrice: parseFloat(f.costPrice) || 0,
      stockQty: parseInt(f.stockQty, 10) || 0,
      daysOfStockRemaining: parseFloat(f.daysOfStockRemaining) || 0,
      sales7d: parseFloat(f.sales7d) || 0,
      sales30d: parseFloat(f.sales30d) || 0,
      sales90d: parseFloat(f.sales90d) || 0,
      rating: parseFloat(f.rating) || 0,
      reviewCount: parseInt(f.reviewCount, 10) || 0,
      month: parseInt(f.month, 10) || 1,
      marginPct: parseFloat(f.marginPct) || 0,
      salesGrowthRate: parseFloat(f.salesGrowthRate) || 0,
    };
    onSubmit(payload, () => {
      setF(EMPTY);
      setPhoto(null);
      setAi({ state: 'idle' });
    });
  };

  const missingLabels = (ai.missing || []).map((k) => AI_FIELD_LABELS[k]).filter(Boolean);

  return (
    <Modal visible={visible} animationType="slide" transparent onRequestClose={onClose}>
      <KeyboardAvoidingView
        behavior={Platform.OS === 'ios' ? 'padding' : undefined}
        style={styles.backdrop}
      >
        <View style={[styles.sheet, P && { backgroundColor: P.bgSoft }]}>
          <View style={[styles.handle, P && { backgroundColor: P.cardLine }]} />
          <View style={styles.headerRow}>
            <Text style={[styles.title, P && { color: P.ink }]}>Nouveau produit</Text>
            <TouchableOpacity onPress={onClose} hitSlop={12}>
              <Text style={[styles.close, P && { color: P.muted }]}>✕</Text>
            </TouchableOpacity>
          </View>

          <ScrollView showsVerticalScrollIndicator={false} keyboardShouldPersistTaps="handled">
            {/* —— Bloc « photo + IA » : pré-remplit la fiche depuis une image —— */}
            <View
              style={[
                styles.aiBox,
                {
                  backgroundColor: P ? P.card : colors.bg,
                  borderColor: P ? P.cardLine : colors.border,
                },
              ]}
            >
              <View style={styles.aiHead}>
                {photo ? (
                  <Image source={{ uri: photo }} style={styles.aiThumb} />
                ) : (
                  <View
                    style={[
                      styles.aiThumb,
                      styles.aiThumbEmpty,
                      {
                        backgroundColor: P ? P.field : colors.bg,
                        borderColor: P ? P.fieldLine : colors.border,
                      },
                    ]}
                  >
                    <Text style={styles.aiThumbEmoji}>🖼️</Text>
                  </View>
                )}
                <View style={{ flex: 1, minWidth: 0 }}>
                  <Text style={[styles.aiTitle, { color: P ? P.ink : colors.text }]}>
                    Remplissage par IA
                  </Text>
                  <Text style={[styles.aiSub, { color: P ? P.muted : colors.muted }]}>
                    Importez une photo du produit : la fiche se pré-remplit automatiquement.
                  </Text>
                </View>
              </View>

              {ai.state === 'loading' ? (
                <View style={styles.aiActions}>
                  <ActivityIndicator size="small" color={P ? P.accent : colors.primary} />
                  <Text style={[styles.aiSub, { color: P ? P.muted : colors.muted }]}>
                    Analyse de la photo en cours…
                  </Text>
                </View>
              ) : (
                <View style={styles.aiActions}>
                  <TouchableOpacity
                    style={[styles.aiBtn, { backgroundColor: P ? P.field : colors.bg }]}
                    onPress={() => pickAndAnalyze(true)}
                    activeOpacity={0.7}
                  >
                    <Text style={[styles.aiBtnText, { color: P ? P.ink : colors.text }]}>
                      📷 Caméra
                    </Text>
                  </TouchableOpacity>
                  <TouchableOpacity
                    style={[styles.aiBtn, { backgroundColor: P ? P.field : colors.bg }]}
                    onPress={() => pickAndAnalyze(false)}
                    activeOpacity={0.7}
                  >
                    <Text style={[styles.aiBtnText, { color: P ? P.ink : colors.text }]}>
                      🖼️ Galerie
                    </Text>
                  </TouchableOpacity>
                </View>
              )}

              {ai.state === 'error' && (
                <View style={[styles.aiBanner, { backgroundColor: P ? P.badSoft : '#FDECEC' }]}>
                  <Text style={[styles.aiBannerText, { color: P ? P.bad : '#C0392B' }]}>
                    {ai.message}
                  </Text>
                </View>
              )}
              {ai.state === 'done' && !ai.isProduct && (
                <View style={[styles.aiBanner, { backgroundColor: P ? P.warnSoft : '#FCF3E3' }]}>
                  <Text style={[styles.aiBannerText, { color: P ? P.warn : '#B87708' }]}>
                    Aucun produit reconnu sur cette photo — réessayez avec une image plus nette.
                  </Text>
                </View>
              )}
              {ai.state === 'done' && ai.isProduct && missingLabels.length > 0 && (
                <View style={[styles.aiBanner, { backgroundColor: P ? P.warnSoft : '#FCF3E3' }]}>
                  <Text style={[styles.aiBannerText, { color: P ? P.warn : '#B87708' }]}>
                    L'IA n'a pas pu déterminer : {missingLabels.join(', ')}. Merci de compléter
                    ces champs avant l'ajout au catalogue.
                  </Text>
                </View>
              )}
              {ai.state === 'done' && ai.isProduct && missingLabels.length === 0 && (
                <View style={[styles.aiBanner, { backgroundColor: P ? P.okSoft : '#E8F7F0' }]}>
                  <Text style={[styles.aiBannerText, { color: P ? P.ok : '#1B9E63' }]}>
                    Fiche pré-remplie — vérifiez les valeurs, puis saisissez les données métier
                    (stock, coûts, ventes…).
                  </Text>
                </View>
              )}
            </View>

            <Field label="Nom du produit" value={f.name} onChangeText={set('name')} placeholder="Ex. Huile d'olive Chemlali 1L" />

            <Text style={[styles.catLabel, P && { color: P.muted }]}>Catégorie</Text>
            <View style={styles.catRow}>
              {CATEGORIES.map((c) => {
                const active = f.categoryEnc === c;
                const [bg, fg] = CAT_COLORS[c];
                const inactiveBg = P ? P.field : colors.bg;
                const inactiveFg = P ? P.muted : colors.muted;
                const activeBg = P ? P.accent : bg;
                const activeFg = P ? P.accentInk : fg;
                return (
                  <TouchableOpacity
                    key={c}
                    style={[styles.catChip, { backgroundColor: active ? activeBg : inactiveBg }]}
                    onPress={() => set('categoryEnc')(c)}
                    activeOpacity={0.7}
                  >
                    <Text style={[styles.catChipText, { color: active ? activeFg : inactiveFg }]}>
                      {c}
                    </Text>
                  </TouchableOpacity>
                );
              })}
            </View>

            <SegmentPicker label="Saisonnalité" options={SEASONS} value={f.seasonEnc} onChange={set('seasonEnc')} />

            <View style={styles.row}>
              <Field label="Prix de vente (TND)" value={f.unitPrice} onChangeText={set('unitPrice')} keyboardType="numeric" placeholder="0.00" />
              <Field label="Coût unitaire (TND)" value={f.costPrice} onChangeText={set('costPrice')} keyboardType="numeric" placeholder="0.00" />
            </View>
            <View style={styles.row}>
              <Field label="Stock" value={f.stockQty} onChangeText={set('stockQty')} keyboardType="numeric" placeholder="0" />
              <Field label="Jours de stock" value={f.daysOfStockRemaining} onChangeText={set('daysOfStockRemaining')} keyboardType="numeric" placeholder="0" />
            </View>
            <View style={styles.row}>
              <Field label="Ventes 7j" value={f.sales7d} onChangeText={set('sales7d')} keyboardType="numeric" placeholder="0" />
              <Field label="Ventes 30j" value={f.sales30d} onChangeText={set('sales30d')} keyboardType="numeric" placeholder="0" />
              <Field label="Ventes 90j" value={f.sales90d} onChangeText={set('sales90d')} keyboardType="numeric" placeholder="0" />
            </View>
            <View style={styles.row}>
              <Field label="Note (0-5)" value={f.rating} onChangeText={set('rating')} keyboardType="numeric" placeholder="4.5" />
              <Field label="Nb avis" value={f.reviewCount} onChangeText={set('reviewCount')} keyboardType="numeric" placeholder="0" />
              <Field label="Mois (1-12)" value={f.month} onChangeText={set('month')} keyboardType="numeric" placeholder="1" />
            </View>
            <View style={styles.row}>
              <Field label="Marge %" value={f.marginPct} onChangeText={set('marginPct')} keyboardType="numeric" placeholder="0.30" />
              <Field label="Taux croissance" value={f.salesGrowthRate} onChangeText={set('salesGrowthRate')} keyboardType="numeric" placeholder="0.15" />
            </View>

            <PrimaryButton title="Ajouter le produit" onPress={submit} style={styles.submit} />
          </ScrollView>
        </View>
      </KeyboardAvoidingView>
    </Modal>
  );
}

const styles = StyleSheet.create({
  backdrop: { flex: 1, backgroundColor: 'rgba(15,7,24,0.6)', justifyContent: 'flex-end' },
  sheet: {
    backgroundColor: colors.card,
    borderTopLeftRadius: 26,
    borderTopRightRadius: 26,
    paddingHorizontal: 20,
    paddingBottom: 24,
    maxHeight: '90%',
  },
  handle: {
    alignSelf: 'center',
    width: 40,
    height: 4,
    borderRadius: 2,
    backgroundColor: colors.border,
    marginVertical: 10,
  },
  headerRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginBottom: 14,
  },
  title: { fontSize: 17, fontWeight: '800', color: colors.text },
  close: { fontSize: 18, color: colors.muted, padding: 4 },
  row: { flexDirection: 'row', gap: 10 },
  submit: { marginTop: 6, marginBottom: 10 },
  catLabel: {
    fontSize: 10.5,
    fontWeight: '700',
    color: colors.muted,
    marginBottom: 5,
    textTransform: 'uppercase',
    letterSpacing: 0.5,
  },
  catRow: { flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginBottom: 12 },
  catChip: {
    borderRadius: 99,
    paddingHorizontal: 12,
    paddingVertical: 7,
  },
  catChipText: { fontSize: 11.5, fontWeight: '600' },
  aiBox: {
    borderWidth: 1,
    borderRadius: 15,
    padding: 12,
    marginBottom: 14,
  },
  aiHead: { flexDirection: 'row', alignItems: 'center', gap: 11 },
  aiThumb: { width: 46, height: 46, borderRadius: 12 },
  aiThumbEmpty: {
    borderWidth: 1.5,
    borderStyle: 'dashed',
    alignItems: 'center',
    justifyContent: 'center',
  },
  aiThumbEmoji: { fontSize: 20 },
  aiTitle: { fontSize: 13.5, fontWeight: '800' },
  aiSub: { fontSize: 11, marginTop: 2, lineHeight: 15 },
  aiActions: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    marginTop: 11,
  },
  aiBtn: {
    flex: 1,
    borderRadius: 11,
    paddingVertical: 9,
    alignItems: 'center',
  },
  aiBtnText: { fontSize: 12, fontWeight: '700' },
  aiBanner: {
    borderRadius: 11,
    paddingHorizontal: 11,
    paddingVertical: 9,
    marginTop: 10,
  },
  aiBannerText: { fontSize: 11.5, fontWeight: '600', lineHeight: 16 },
});
