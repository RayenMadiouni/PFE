import React from 'react';
import Svg, { Circle, Path } from 'react-native-svg';

// Éléments de marque et icônes du design « HNCDCOMMERCE »
const stroke = { fill: 'none', strokeLinecap: 'round', strokeLinejoin: 'round' };

// Logo HNCDêv (triangles azur/ambre + points colorés)
export const LogoMark = ({ size = 24 }) => (
  <Svg width={size} height={size} viewBox="0 0 44 44">
    <Path d="M8 26 L20 17 L17 28 Z" fill="#2B9FE0" />
    <Path d="M20 17 L33 11 L28 23 Z" fill="#F5A623" />
    <Path d="M28 23 L38 20 L33 30 Z" fill="#F7C948" />
    <Circle cx="14" cy="34" r="2.4" fill="#F5A623" />
    <Circle cx="21" cy="34" r="2.4" fill="#F7C948" />
    <Circle cx="28" cy="34" r="2.4" fill="#2B9FE0" />
    <Circle cx="35" cy="34" r="2.4" fill="#8B5CF6" />
  </Svg>
);

export const IconBag = ({ size = 19, color }) => (
  <Svg width={size} height={size} viewBox="0 0 24 24" stroke={color} strokeWidth={2} {...stroke}>
    <Path d="M6 7h12l1.5 13.5a1 1 0 0 1-1 1.1h-13a1 1 0 0 1-1-1.1L6 7Z" />
    <Path d="M8.5 9.5V6a3.5 3.5 0 0 1 7 0v3.5" />
  </Svg>
);

export const IconShieldCheck = ({ size = 19, color }) => (
  <Svg width={size} height={size} viewBox="0 0 24 24" stroke={color} strokeWidth={2} {...stroke}>
    <Path d="M12 2 4 5.5v5.2c0 5 3.4 8.6 8 10.3 4.6-1.7 8-5.3 8-10.3V5.5L12 2Z" />
    <Path d="m9 12 2.2 2.2L15.5 9.5" />
  </Svg>
);

export const IconSun = ({ size = 16, color }) => (
  <Svg width={size} height={size} viewBox="0 0 24 24" stroke={color} strokeWidth={2.2} {...stroke}>
    <Circle cx="12" cy="12" r="4.2" />
    <Path d="M12 2.5v2.4M12 19.1v2.4M2.5 12h2.4M19.1 12h2.4M5 5l1.7 1.7M17.3 17.3 19 19M19 5l-1.7 1.7M6.7 17.3 5 19" />
  </Svg>
);

export const IconMoon = ({ size = 16, color }) => (
  <Svg width={size} height={size} viewBox="0 0 24 24" stroke={color} strokeWidth={2.2} {...stroke}>
    <Path d="M20.5 14.5A8.5 8.5 0 1 1 9.5 3.5a7 7 0 0 0 11 11Z" />
  </Svg>
);

// « Cerveau » du moteur de recommandations ML
export const IconBrain = ({ size = 20, color }) => (
  <Svg width={size} height={size} viewBox="0 0 24 24" stroke={color} strokeWidth={1.9} {...stroke}>
    <Path d="M12 3a3.5 3.5 0 0 0-3.5 3.5c-1.9.4-3 1.8-3 3.5 0 0.9.3 1.7.9 2.4A3.4 3.4 0 0 0 5 15.5C5 17.4 6.6 19 8.5 19c.4 1.2 1.5 2 3.5 2s3.1-.8 3.5-2c1.9 0 3.5-1.6 3.5-3.5 0-1.2-.5-2.2-1.4-2.9.6-.7.9-1.5.9-2.4 0-1.7-1.1-3.1-3-3.5A3.5 3.5 0 0 0 12 3Z" />
    <Path d="M12 8v8M9.5 11.5h5" />
  </Svg>
);
