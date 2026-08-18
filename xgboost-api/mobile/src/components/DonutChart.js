import React from 'react';
import { StyleSheet, Text, View } from 'react-native';
import Svg, { Circle, G } from 'react-native-svg';
import { useAdminPalette } from '../adminTheme';
import { colors } from '../theme';

// Donut de répartition des décisions (design HNCDCOMMERCE :
// segments espacés, total au centre, légende avec valeur et %)
// segments: [{ value, color, label }]
export default function DonutChart({
  segments,
  size = 128,
  strokeWidth = 14,
  centerLabel = 'recos',
}) {
  const P = useAdminPalette();
  const total = segments.reduce((s, x) => s + x.value, 0);
  const radius = (size - strokeWidth) / 2;
  const circumference = 2 * Math.PI * radius;
  const gap = total > 0 && segments.filter((s) => s.value > 0).length > 1 ? 3 : 0;

  let offset = 0;
  const arcs = segments
    .filter((s) => s.value > 0)
    .map((s, i) => {
      const fraction = s.value / total;
      const len = Math.max(fraction * circumference - gap, 2);
      const arc = (
        <Circle
          key={i}
          cx={size / 2}
          cy={size / 2}
          r={radius}
          stroke={s.color}
          strokeWidth={strokeWidth}
          strokeDasharray={`${len} ${circumference - len}`}
          strokeDashoffset={-(offset + gap / 2)}
          strokeLinecap="butt"
          fill="none"
        />
      );
      offset += fraction * circumference;
      return arc;
    });

  const inkColor = P ? P.ink : colors.text;
  const mutedColor = P ? P.muted : colors.muted;

  return (
    <View style={styles.row}>
      <View style={{ width: size, height: size }}>
        <Svg width={size} height={size}>
          <G rotation={-90} originX={size / 2} originY={size / 2}>
            {total === 0 ? (
              <Circle
                cx={size / 2}
                cy={size / 2}
                r={radius}
                stroke={P ? P.field : colors.border}
                strokeWidth={strokeWidth}
                fill="none"
              />
            ) : (
              arcs
            )}
          </G>
        </Svg>
        <View style={styles.center} pointerEvents="none">
          <Text style={[styles.total, { color: inkColor }]}>{total}</Text>
          <Text style={[styles.totalLabel, { color: mutedColor }]}>{centerLabel}</Text>
        </View>
      </View>

      <View style={styles.legend}>
        {segments.map((s, i) => {
          const pct = total > 0 ? Math.round((s.value / total) * 100) : 0;
          return (
            <View key={i} style={styles.legendRow}>
              <View style={[styles.dot, { backgroundColor: s.color }]} />
              <Text style={[styles.legendLabel, { color: P ? P.ink : colors.muted }]} numberOfLines={1}>
                {s.label}
              </Text>
              <Text style={[styles.legendValue, { color: inkColor }]}>{s.value}</Text>
              <Text style={[styles.legendPct, { color: mutedColor }]}>{pct} %</Text>
            </View>
          );
        })}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', alignItems: 'center', gap: 16 },
  center: {
    ...StyleSheet.absoluteFillObject,
    alignItems: 'center',
    justifyContent: 'center',
  },
  total: { fontSize: 24, fontWeight: '800', fontVariant: ['tabular-nums'] },
  totalLabel: { fontSize: 10, fontWeight: '700', letterSpacing: 0.5 },
  legend: { flex: 1, gap: 9 },
  legendRow: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  dot: { width: 9, height: 9, borderRadius: 3 },
  legendLabel: { flex: 1, fontSize: 12.5, fontWeight: '600' },
  legendValue: { fontSize: 13, fontWeight: '800', fontVariant: ['tabular-nums'] },
  legendPct: {
    width: 38,
    textAlign: 'right',
    fontSize: 11,
    fontWeight: '600',
    fontVariant: ['tabular-nums'],
  },
});
