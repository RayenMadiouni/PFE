import React from 'react';
import { StyleSheet, Text, TextInput, TouchableOpacity, View } from 'react-native';
import { useAdminPalette } from '../adminTheme';
import { colors, shadow } from '../theme';
import { IconAlert, IconSearch } from './icons';

// Composants partagés. Dans l'espace admin (AdminThemeContext fourni),
// ils adoptent le design « HNCDCOMMERCE » ; ailleurs (espace client),
// ils conservent le style historique de la maquette Mini ERP.

export function Card({ style, children }) {
  const P = useAdminPalette();
  return (
    <View
      style={[
        P
          ? { backgroundColor: P.card, borderWidth: 1, borderColor: P.cardLine, borderRadius: 18, padding: 15 }
          : styles.card,
        style,
      ]}
    >
      {children}
    </View>
  );
}

export function SectionTitle({ children, right }) {
  const P = useAdminPalette();
  return (
    <View style={styles.sectionRow}>
      <Text
        style={
          P
            ? { fontSize: 12, fontWeight: '800', letterSpacing: 1, textTransform: 'uppercase', color: P.muted }
            : styles.sectionTitle
        }
      >
        {children}
      </Text>
      {right}
    </View>
  );
}

export function Badge({ label, color, soft }) {
  return (
    <View style={[styles.badge, { backgroundColor: soft }]}>
      <Text style={[styles.badgeText, { color }]}>{label}</Text>
    </View>
  );
}

// Barre de confiance
export function ConfBar({ value, color }) {
  const P = useAdminPalette();
  return (
    <View style={styles.confRow}>
      <View style={[styles.confTrack, P && { backgroundColor: P.field }]}>
        <View style={[styles.confFill, { width: `${value}%`, backgroundColor: color }]} />
      </View>
      <Text style={[styles.confValue, { color }]}>{value} %</Text>
    </View>
  );
}

// Carte KPI. Version admin : pastille d'icône au-dessus, gros chiffre, libellé.
export function KpiCard({ label, value, icon, color, soft, sub, style }) {
  const P = useAdminPalette();
  if (P) {
    return (
      <Card style={[{ flex: 1, borderRadius: 16, paddingVertical: 13, paddingHorizontal: 14 }, style]}>
        {!!icon && (
          <View
            style={{
              width: 30,
              height: 30,
              borderRadius: 10,
              alignItems: 'center',
              justifyContent: 'center',
              marginBottom: 9,
              backgroundColor: soft || P.accentSoft,
            }}
          >
            {icon}
          </View>
        )}
        <Text style={{ fontSize: 22, fontWeight: '800', color: P.ink, fontVariant: ['tabular-nums'] }}>
          {value}
        </Text>
        <Text style={{ fontSize: 11, fontWeight: '600', color: P.muted, marginTop: 4, lineHeight: 14 }}>
          {label}
        </Text>
        {!!sub && <Text style={[{ fontSize: 10.5, fontWeight: '700' }, color && { color }]}>{sub}</Text>}
      </Card>
    );
  }
  return (
    <Card style={[styles.kpi, style]}>
      <View style={styles.kpiHeader}>
        {!!icon && (
          <View style={[styles.kpiIcon, { backgroundColor: soft || colors.primarySoft }]}>{icon}</View>
        )}
        <Text style={styles.kpiLabel} numberOfLines={1}>
          {label}
        </Text>
      </View>
      <View style={styles.kpiValueRow}>
        <Text style={styles.kpiValue}>{value}</Text>
        {!!sub && <Text style={[styles.kpiSub, color && { color }]}>{sub}</Text>}
      </View>
    </Card>
  );
}

// Bouton-filtre pilule. Admin : contour discret, actif = ambre plein.
export function Chip({ label, active, onPress }) {
  const P = useAdminPalette();
  if (P) {
    return (
      <TouchableOpacity
        onPress={onPress}
        activeOpacity={0.7}
        style={[
          {
            paddingHorizontal: 12,
            paddingVertical: 7,
            borderRadius: 99,
            borderWidth: 1,
            borderColor: P.cardLine,
            backgroundColor: 'transparent',
            marginRight: 6,
          },
          active && { backgroundColor: P.accent, borderColor: P.accent },
        ]}
      >
        <Text style={{ fontSize: 11.5, fontWeight: '700', color: active ? P.accentInk : P.muted }}>
          {label}
        </Text>
      </TouchableOpacity>
    );
  }
  return (
    <TouchableOpacity
      onPress={onPress}
      style={[styles.chip, active && styles.chipActive]}
      activeOpacity={0.7}
    >
      <Text style={[styles.chipText, active && styles.chipTextActive]}>{label}</Text>
    </TouchableOpacity>
  );
}

export function EmptyState({ title, message }) {
  const P = useAdminPalette();
  return (
    <Card style={styles.empty}>
      <View style={[styles.emptyIcon, P && { backgroundColor: P.field }]}>
        <IconSearch size={20} color={P ? P.muted : colors.muted} />
      </View>
      {!!title && <Text style={[styles.emptyTitle, P && { color: P.ink }]}>{title}</Text>}
      <Text style={[styles.emptyText, P && { color: P.muted }]}>{message}</Text>
    </Card>
  );
}

// Bandeau « API injoignable — données de démonstration »
export function OfflineBanner({ onRetry, message }) {
  const P = useAdminPalette();
  const ink = P ? P.warn : '#8A5220';
  return (
    <View
      style={[
        styles.offline,
        P && { backgroundColor: P.warnSoft, borderColor: P.cardLine },
      ]}
    >
      <IconAlert color={ink} />
      <Text style={[styles.offlineText, { color: ink }]}>
        {message || 'API Spring Boot injoignable (port 8089) — affichage des données de démonstration.'}
      </Text>
      {!!onRetry && (
        <TouchableOpacity onPress={onRetry} hitSlop={8}>
          <Text style={[styles.offlineRetry, { color: ink }]}>Réessayer</Text>
        </TouchableOpacity>
      )}
    </View>
  );
}

export function SearchBar({ value, onChangeText, placeholder }) {
  const P = useAdminPalette();
  return (
    <View
      style={
        P
          ? {
              flexDirection: 'row',
              alignItems: 'center',
              gap: 9,
              backgroundColor: P.field,
              borderWidth: 1.5,
              borderColor: P.fieldLine,
              borderRadius: 14,
              paddingHorizontal: 13,
            }
          : styles.search
      }
    >
      <IconSearch color={P ? P.muted : colors.muted} />
      <TextInput
        style={[styles.searchInput, P && { color: P.ink, paddingVertical: 12 }]}
        value={value}
        onChangeText={onChangeText}
        placeholder={placeholder}
        placeholderTextColor={P ? P.muted : colors.faint}
        autoCorrect={false}
      />
    </View>
  );
}

export function PrimaryButton({ title, icon, onPress, disabled, style, color }) {
  const P = useAdminPalette();
  if (P) {
    return (
      <TouchableOpacity
        onPress={onPress}
        disabled={disabled}
        activeOpacity={0.8}
        style={[
          {
            flexDirection: 'row',
            alignItems: 'center',
            justifyContent: 'center',
            gap: 7,
            backgroundColor: color || P.accent,
            borderRadius: 13,
            paddingVertical: 12,
            paddingHorizontal: 16,
            shadowColor: color || P.accent,
            shadowOpacity: 0.4,
            shadowRadius: 9,
            shadowOffset: { width: 0, height: 6 },
            elevation: 4,
          },
          disabled && { opacity: 0.45 },
          style,
        ]}
      >
        {icon}
        <Text style={{ color: P.accentInk, fontSize: 13, fontWeight: '800' }}>{title}</Text>
      </TouchableOpacity>
    );
  }
  return (
    <TouchableOpacity
      onPress={onPress}
      disabled={disabled}
      activeOpacity={0.8}
      style={[styles.primaryBtn, color && { backgroundColor: color }, disabled && { opacity: 0.5 }, style]}
    >
      {icon}
      <Text style={styles.primaryBtnText}>{title}</Text>
    </TouchableOpacity>
  );
}

export function GhostButton({ title, onPress, style }) {
  const P = useAdminPalette();
  return (
    <TouchableOpacity
      onPress={onPress}
      activeOpacity={0.7}
      style={[
        P
          ? {
              borderRadius: 13,
              paddingVertical: 11,
              paddingHorizontal: 16,
              alignItems: 'center',
              backgroundColor: P.card,
              borderWidth: 1,
              borderColor: P.cardLine,
            }
          : styles.ghostBtn,
        style,
      ]}
    >
      <Text style={[styles.ghostBtnText, P && { color: P.ink }]}>{title}</Text>
    </TouchableOpacity>
  );
}

export function Field({ label, ...inputProps }) {
  const P = useAdminPalette();
  return (
    <View style={styles.field}>
      <Text style={[styles.fieldLabel, P && { color: P.muted }]}>{label}</Text>
      <TextInput
        style={
          P
            ? {
                backgroundColor: P.field,
                borderRadius: 13,
                borderWidth: 1.5,
                borderColor: P.fieldLine,
                paddingHorizontal: 13,
                paddingVertical: 11,
                fontSize: 13,
                color: P.ink,
              }
            : styles.fieldInput
        }
        placeholderTextColor={P ? P.muted : colors.faint}
        {...inputProps}
      />
    </View>
  );
}

// Sélecteur segmenté (remplace les <select> du web)
export function SegmentPicker({ label, options, value, onChange }) {
  const P = useAdminPalette();
  return (
    <View style={styles.field}>
      <Text style={[styles.fieldLabel, P && { color: P.muted }]}>{label}</Text>
      <View style={[styles.segmentRow, P && { backgroundColor: P.field, borderRadius: 13 }]}>
        {options.map((opt) => {
          const active = value === opt.value;
          return (
            <TouchableOpacity
              key={opt.value}
              onPress={() => onChange(opt.value)}
              style={[
                styles.segment,
                P && { borderRadius: 11 },
                active && (P ? { backgroundColor: P.accent } : styles.segmentActive),
              ]}
              activeOpacity={0.7}
            >
              <Text
                style={[
                  styles.segmentText,
                  P && { color: active ? P.accentInk : P.muted },
                  !P && active && styles.segmentTextActive,
                ]}
                numberOfLines={1}
              >
                {opt.label}
              </Text>
            </TouchableOpacity>
          );
        })}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  card: {
    backgroundColor: colors.card,
    borderRadius: 16,
    padding: 16,
    ...shadow,
  },
  sectionRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginBottom: 10,
    marginTop: 6,
  },
  sectionTitle: { fontSize: 14, fontWeight: '700', color: colors.text },
  badge: {
    paddingHorizontal: 10,
    paddingVertical: 3,
    borderRadius: 99,
    alignSelf: 'flex-start',
  },
  badgeText: { fontSize: 11, fontWeight: '600' },
  confRow: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  confTrack: {
    flex: 1,
    height: 6,
    borderRadius: 3,
    backgroundColor: colors.bg,
    overflow: 'hidden',
  },
  confFill: { height: 6, borderRadius: 3 },
  confValue: {
    fontSize: 13,
    fontWeight: '800',
    minWidth: 44,
    textAlign: 'right',
    fontVariant: ['tabular-nums'],
  },
  kpi: { flex: 1, paddingVertical: 14, paddingHorizontal: 14 },
  kpiHeader: { flexDirection: 'row', alignItems: 'center', gap: 7, marginBottom: 9 },
  kpiIcon: {
    width: 26,
    height: 26,
    borderRadius: 8,
    alignItems: 'center',
    justifyContent: 'center',
  },
  kpiLabel: { fontSize: 11, color: colors.muted, fontWeight: '600', flex: 1 },
  kpiValueRow: { flexDirection: 'row', alignItems: 'baseline', gap: 7 },
  kpiValue: { fontSize: 24, fontWeight: '800', color: colors.text },
  kpiSub: { fontSize: 10.5, fontWeight: '700' },
  chip: {
    paddingHorizontal: 14,
    paddingVertical: 7,
    borderRadius: 99,
    backgroundColor: colors.card,
    marginRight: 7,
    ...shadow,
  },
  chipActive: { backgroundColor: colors.navy },
  chipText: { fontSize: 11.5, fontWeight: '600', color: colors.muted },
  chipTextActive: { color: '#fff' },
  empty: { alignItems: 'center', paddingVertical: 40, gap: 8 },
  emptyIcon: {
    width: 44,
    height: 44,
    borderRadius: 14,
    backgroundColor: colors.bg,
    alignItems: 'center',
    justifyContent: 'center',
  },
  emptyTitle: { fontSize: 13, fontWeight: '700', color: colors.text },
  emptyText: { color: colors.muted, fontSize: 12, textAlign: 'center', lineHeight: 18 },
  offline: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 9,
    backgroundColor: colors.promoSoft,
    borderWidth: 1,
    borderColor: 'rgba(217,126,51,0.25)',
    borderRadius: 12,
    paddingHorizontal: 13,
    paddingVertical: 10,
  },
  offlineText: { flex: 1, fontSize: 11.5, color: '#8A5220', lineHeight: 16 },
  offlineRetry: {
    fontSize: 11.5,
    fontWeight: '700',
    color: '#8A5220',
    textDecorationLine: 'underline',
  },
  search: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 9,
    backgroundColor: colors.card,
    borderRadius: 99,
    paddingHorizontal: 14,
    ...shadow,
  },
  searchInput: { flex: 1, paddingVertical: 10, fontSize: 13, color: colors.text },
  primaryBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 7,
    backgroundColor: colors.primary,
    borderRadius: 99,
    paddingVertical: 12,
    paddingHorizontal: 18,
    shadowColor: colors.primary,
    shadowOpacity: 0.35,
    shadowRadius: 8,
    shadowOffset: { width: 0, height: 2 },
    elevation: 3,
  },
  primaryBtnText: { color: '#fff', fontSize: 13, fontWeight: '700' },
  ghostBtn: {
    borderRadius: 99,
    paddingVertical: 11,
    paddingHorizontal: 18,
    alignItems: 'center',
    backgroundColor: colors.card,
    borderWidth: 1,
    borderColor: colors.border,
  },
  ghostBtnText: { fontSize: 12.5, fontWeight: '600', color: colors.muted },
  field: { marginBottom: 12, flex: 1 },
  fieldLabel: {
    fontSize: 10.5,
    fontWeight: '700',
    color: colors.muted,
    marginBottom: 5,
    textTransform: 'uppercase',
    letterSpacing: 0.5,
  },
  fieldInput: {
    backgroundColor: colors.card,
    borderRadius: 10,
    borderWidth: 1,
    borderColor: colors.border,
    paddingHorizontal: 12,
    paddingVertical: 10,
    fontSize: 13,
    color: colors.text,
  },
  segmentRow: {
    flexDirection: 'row',
    backgroundColor: colors.bg,
    borderRadius: 99,
    padding: 3,
    gap: 3,
  },
  segment: {
    flex: 1,
    paddingVertical: 8,
    borderRadius: 99,
    alignItems: 'center',
  },
  segmentActive: { backgroundColor: colors.navy },
  segmentText: { fontSize: 11.5, fontWeight: '600', color: colors.muted },
  segmentTextActive: { color: '#fff' },
});
