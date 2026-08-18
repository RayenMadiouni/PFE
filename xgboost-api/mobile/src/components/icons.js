import React from 'react';
import Svg, { Circle, Line, Path, Polygon, Polyline, Rect } from 'react-native-svg';

// Icônes SVG style "feather" reprises de la maquette Mini ERP
const base = { fill: 'none', strokeWidth: 2, strokeLinecap: 'round', strokeLinejoin: 'round' };

export function IconDashboard({ size = 20, color }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24" stroke={color} {...base}>
      <Rect x="3" y="3" width="7" height="9" rx="1.5" />
      <Rect x="14" y="3" width="7" height="5" rx="1.5" />
      <Rect x="14" y="12" width="7" height="9" rx="1.5" />
      <Rect x="3" y="16" width="7" height="5" rx="1.5" />
    </Svg>
  );
}

export function IconBox({ size = 20, color }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24" stroke={color} {...base}>
      <Path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z" />
      <Polyline points="3.27,6.96 12,12.01 20.73,6.96" />
      <Line x1="12" y1="22.08" x2="12" y2="12" />
    </Svg>
  );
}

export function IconTrend({ size = 20, color }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24" stroke={color} {...base}>
      <Polyline points="23,6 13.5,15.5 8.5,10.5 1,18" />
      <Polyline points="17,6 23,6 23,12" />
    </Svg>
  );
}

export function IconUsers({ size = 20, color }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24" stroke={color} {...base}>
      <Path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2" />
      <Circle cx="9" cy="7" r="4" />
      <Path d="M23 21v-2a4 4 0 0 0-3-3.87" />
      <Path d="M16 3.13a4 4 0 0 1 0 7.75" />
    </Svg>
  );
}

export function IconBot({ size = 20, color }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24" stroke={color} {...base}>
      <Rect x="4" y="4" width="16" height="16" rx="4" />
      <Rect x="9" y="9" width="6" height="6" rx="1.5" />
      <Line x1="9" y1="1.5" x2="9" y2="4" />
      <Line x1="15" y1="1.5" x2="15" y2="4" />
    </Svg>
  );
}

export function IconTrash({ size = 16, color }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24" stroke={color} {...base}>
      <Polyline points="3,6 5,6 21,6" />
      <Path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" />
    </Svg>
  );
}

export function IconPlus({ size = 16, color, strokeWidth = 2.4 }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24" stroke={color} {...base} strokeWidth={strokeWidth}>
      <Line x1="12" y1="5" x2="12" y2="19" />
      <Line x1="5" y1="12" x2="19" y2="12" />
    </Svg>
  );
}

export function IconRefresh({ size = 15, color }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24" stroke={color} {...base} strokeWidth={2.2}>
      <Polyline points="23,4 23,10 17,10" />
      <Path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10" />
    </Svg>
  );
}

export function IconBolt({ size = 15, color }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24" stroke={color} {...base} strokeWidth={2.2}>
      <Polygon points="13,2 3,14 12,14 11,22 21,10 12,10 13,2" />
    </Svg>
  );
}

export function IconShield({ size = 15, color }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24" stroke={color} {...base}>
      <Path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
    </Svg>
  );
}

export function IconUser({ size = 15, color }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24" stroke={color} {...base}>
      <Path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2" />
      <Circle cx="12" cy="7" r="4" />
    </Svg>
  );
}

export function IconLogout({ size = 16, color }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24" stroke={color} {...base}>
      <Path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" />
      <Polyline points="16,17 21,12 16,7" />
      <Line x1="21" y1="12" x2="9" y2="12" />
    </Svg>
  );
}

export function IconCart({ size = 18, color }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24" stroke={color} {...base}>
      <Circle cx="9" cy="21" r="1" />
      <Circle cx="20" cy="21" r="1" />
      <Path d="M1 1h4l2.68 13.39a2 2 0 0 0 2 1.61h9.72a2 2 0 0 0 2-1.61L23 6H6" />
    </Svg>
  );
}

export function IconSend({ size = 14, color }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24" stroke={color} {...base} strokeWidth={2.2}>
      <Line x1="22" y1="2" x2="11" y2="13" />
      <Polygon points="22,2 15,22 11,13 2,9 22,2" />
    </Svg>
  );
}

export function IconChat({ size = 22, color }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24" stroke={color} {...base}>
      <Path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
    </Svg>
  );
}

export function IconStar({ size = 11, color = '#E8B33C' }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24" fill={color}>
      <Polygon points="12,2 15.09,8.26 22,9.27 17,14.14 18.18,21.02 12,17.77 5.82,21.02 7,14.14 2,9.27 8.91,8.26 12,2" />
    </Svg>
  );
}

export function IconEye({ size = 15, color }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24" stroke={color} {...base}>
      <Path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z" />
      <Circle cx="12" cy="12" r="3" />
    </Svg>
  );
}

export function IconEyeOff({ size = 15, color }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24" stroke={color} {...base}>
      <Path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19m-6.72-1.07a3 3 0 1 1-4.24-4.24" />
      <Line x1="1" y1="1" x2="23" y2="23" />
    </Svg>
  );
}

export function IconSearch({ size = 14, color }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24" stroke={color} {...base}>
      <Circle cx="11" cy="11" r="8" />
      <Line x1="21" y1="21" x2="16.65" y2="16.65" />
    </Svg>
  );
}

export function IconClose({ size = 14, color }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24" stroke={color} {...base} strokeWidth={2.2}>
      <Line x1="18" y1="6" x2="6" y2="18" />
      <Line x1="6" y1="6" x2="18" y2="18" />
    </Svg>
  );
}

export function IconClock({ size = 13, color }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24" stroke={color} {...base}>
      <Circle cx="12" cy="12" r="10" />
      <Polyline points="12,6 12,12 16,14" />
    </Svg>
  );
}

export function IconTag({ size = 13, color }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24" stroke={color} {...base}>
      <Path d="M20.59 13.41 13.42 20.6a2 2 0 0 1-2.83 0L2.59 12.6V2.6h10l8 8a2 2 0 0 1 0 2.81z" />
      <Line x1="7" y1="7.6" x2="7.01" y2="7.6" />
    </Svg>
  );
}

export function IconBuilding({ size = 13, color }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24" stroke={color} {...base}>
      <Path d="M3 21h18" />
      <Path d="M5 21V7l8-4v18" />
      <Path d="M19 21V11l-6-4" />
    </Svg>
  );
}

export function IconInbox({ size = 20, color }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24" stroke={color} {...base}>
      <Polyline points="22,12 16,12 14,15 10,15 8,12 2,12" />
      <Path d="M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z" />
    </Svg>
  );
}

export function IconCheck({ size = 14, color }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24" stroke={color} {...base} strokeWidth={2.4}>
      <Polyline points="20,6 9,17 4,12" />
    </Svg>
  );
}

export function IconLink({ size = 12, color }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24" stroke={color} {...base}>
      <Path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71" />
      <Path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71" />
    </Svg>
  );
}

export function IconAlert({ size = 15, color }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24" stroke={color} {...base}>
      <Path d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z" />
      <Line x1="12" y1="9" x2="12" y2="13" />
      <Line x1="12" y1="17" x2="12.01" y2="17" />
    </Svg>
  );
}
