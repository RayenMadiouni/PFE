import React, { useCallback, useRef, useState } from 'react';
import { Animated, StyleSheet, Text } from 'react-native';

// Petit toast maison (équivalent du showToast() du frontend web)
export function useToast() {
  const [msg, setMsg] = useState(null);
  const opacity = useRef(new Animated.Value(0)).current;
  const timer = useRef(null);

  const show = useCallback((message) => {
    setMsg(message);
    if (timer.current) clearTimeout(timer.current);
    Animated.timing(opacity, { toValue: 1, duration: 180, useNativeDriver: true }).start();
    timer.current = setTimeout(() => {
      Animated.timing(opacity, { toValue: 0, duration: 250, useNativeDriver: true }).start(() =>
        setMsg(null)
      );
    }, 2600);
  }, [opacity]);

  const toast = msg ? (
    <Animated.View style={[styles.toast, { opacity }]} pointerEvents="none">
      <Text style={styles.toastText}>{msg}</Text>
    </Animated.View>
  ) : null;

  return { show, toast };
}

const styles = StyleSheet.create({
  toast: {
    position: 'absolute',
    bottom: 24,
    alignSelf: 'center',
    backgroundColor: '#0F1E38',
    paddingHorizontal: 20,
    paddingVertical: 12,
    borderRadius: 99,
    maxWidth: '85%',
    zIndex: 100,
  },
  toastText: { color: '#fff', fontSize: 13, fontWeight: '500' },
});
