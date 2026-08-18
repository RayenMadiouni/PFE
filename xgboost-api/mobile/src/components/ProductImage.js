import React, { useRef, useState } from 'react';
import { Animated, StyleSheet } from 'react-native';

// Photo produit distante, posée par-dessus l'emoji de secours du tile.
// Fond blanc : les packshots (fond blanc studio) se fondent proprement.
// La photo apparaît en fondu une fois chargée ; si l'URL est absente ou
// morte, le composant se retire et laisse l'emoji visible — aucun état
// cassé à l'écran.
export default function ProductImage({ uri, rounded = 12 }) {
  const [failed, setFailed] = useState(false);
  const fade = useRef(new Animated.Value(0)).current;
  if (!uri || failed) return null;
  return (
    <Animated.Image
      source={{ uri }}
      resizeMode="contain"
      style={[
        StyleSheet.absoluteFillObject,
        { backgroundColor: '#fff', borderRadius: rounded, opacity: fade },
      ]}
      onLoad={() =>
        Animated.timing(fade, { toValue: 1, duration: 280, useNativeDriver: true }).start()
      }
      onError={() => setFailed(true)}
    />
  );
}
