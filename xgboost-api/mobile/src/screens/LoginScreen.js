import { StatusBar } from 'expo-status-bar';
import React, { useEffect, useRef, useState } from 'react';
import {
  ActivityIndicator,
  Animated,
  Easing,
  KeyboardAvoidingView,
  Platform,
  SafeAreaView,
  ScrollView,
  StatusBar as RNStatusBar,
  StyleSheet,
  Text,
  TextInput,
  TouchableOpacity,
  View,
} from 'react-native';
import Svg, { Circle, Defs, Path, RadialGradient, Rect, Stop } from 'react-native-svg';
import { api } from '../api/client';
import { IconEye, IconEyeOff } from '../components/icons';

// Écran de connexion — design « HNCDCOMMERCE » (artifact Claude Design).
// Le rôle choisi métamorphose tout l'écran :
//   Client → thème clair, accent azur  |  Admin → thème prune sombre, accent ambre.
// admin → Dashboard | client → Espace Client.
// Si l'API ne répond pas, on passe en « mode démo » et on laisse entrer.

const PALETTES = {
  client: {
    bg: '#FBFAFD',
    bgSoft: '#F3EFF8',
    ink: '#2A1836',
    muted: '#83788F',
    accent: '#2B9FE0',
    accentInk: '#FFFFFF',
    accentSoft: 'rgba(43,159,224,0.12)',
    field: '#FFFFFF',
    fieldLine: '#E3DCEC',
    segBg: '#EDE8F3',
    thumb: '#FFFFFF',
    thumbInk: '#2A1836',
    errorBg: '#FDEEEF',
    errorInk: '#B3261E',
    errorLine: '#F2C4C6',
    orbs: [
      ['#2B9FE0', 0.35],
      ['#F5A623', 0.3],
      ['#3D1E4F', 0.18],
    ],
  },
  admin: {
    bg: '#211230',
    bgSoft: '#2B1A3D',
    ink: '#F4EFF8',
    muted: '#A796B8',
    accent: '#F5A623',
    accentInk: '#2A1503',
    accentSoft: 'rgba(245,166,35,0.16)',
    field: '#2B1A3D',
    fieldLine: '#453257',
    segBg: '#2B1A3D',
    thumb: '#F5A623',
    thumbInk: '#2A1503',
    errorBg: '#47202C',
    errorInk: '#FFB4AB',
    errorLine: '#6E3440',
    orbs: [
      ['#F5A623', 0.22],
      ['#2B9FE0', 0.2],
      ['#A05ADC', 0.16],
    ],
  },
};

const TXT = {
  client: {
    subtitle: 'Content de vous revoir ! Votre boutique vous attend.',
    scope: ['Catalogue', 'Suivi de commandes', 'Assistant chatbot'],
    cta: 'Se connecter',
  },
  admin: {
    subtitle: 'Espace de pilotage sécurisé de la plateforme.',
    scope: ['Dashboard', 'Produits', 'Clients & ML'],
    cta: 'Accéder au dashboard',
  },
};

// ——— Petites icônes propres à cet écran (style du design) ———
const stroke = { fill: 'none', strokeLinecap: 'round', strokeLinejoin: 'round' };

const IconBag = ({ size = 17, color }) => (
  <Svg width={size} height={size} viewBox="0 0 24 24" stroke={color} strokeWidth={2.2} {...stroke}>
    <Path d="M6 7h12l1.5 13.5a1 1 0 0 1-1 1.1h-13a1 1 0 0 1-1-1.1L6 7Z" />
    <Path d="M8.5 9.5V6a3.5 3.5 0 0 1 7 0v3.5" />
  </Svg>
);

const IconShieldCheck = ({ size = 17, color }) => (
  <Svg width={size} height={size} viewBox="0 0 24 24" stroke={color} strokeWidth={2.2} {...stroke}>
    <Path d="M12 2 4 5.5v5.2c0 5 3.4 8.6 8 10.3 4.6-1.7 8-5.3 8-10.3V5.5L12 2Z" />
    <Path d="m9 12 2.2 2.2L15.5 9.5" />
  </Svg>
);

const IconMail = ({ size = 18, color }) => (
  <Svg width={size} height={size} viewBox="0 0 24 24" stroke={color} strokeWidth={2} {...stroke}>
    <Rect x="3" y="5" width="18" height="14" rx="3" />
    <Path d="m3.5 7 8.5 6 8.5-6" />
  </Svg>
);

const IconLock = ({ size = 18, color }) => (
  <Svg width={size} height={size} viewBox="0 0 24 24" stroke={color} strokeWidth={2} {...stroke}>
    <Rect x="4.5" y="10" width="15" height="10" rx="2.5" />
    <Path d="M8 10V7.5a4 4 0 0 1 8 0V10" />
    <Circle cx="12" cy="15" r="1.6" fill={color} stroke="none" />
  </Svg>
);

const IconArrow = ({ size = 18, color }) => (
  <Svg width={size} height={size} viewBox="0 0 24 24" stroke={color} strokeWidth={2.5} {...stroke}>
    <Path d="M4 12h15" />
    <Path d="m13 6 6 6-6 6" />
  </Svg>
);

const IconAlertRound = ({ size = 17, color }) => (
  <Svg width={size} height={size} viewBox="0 0 24 24" stroke={color} strokeWidth={2.2} {...stroke}>
    <Circle cx="12" cy="12" r="9.5" />
    <Path d="M12 7.5v5.5" />
    <Circle cx="12" cy="16.5" r="0.6" fill={color} stroke="none" />
  </Svg>
);

// Logo HNCDêv (triangles azur/ambre + points colorés)
const LogoMark = ({ size = 44 }) => (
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

// Orbe d'ambiance : dégradé radial qui s'estompe (équivalent du blur CSS)
function Orb({ id, size, color, opacity, style }) {
  return (
    <Svg width={size} height={size} style={[styles.orb, style]} pointerEvents="none">
      <Defs>
        <RadialGradient id={id} cx="50%" cy="50%" r="50%">
          <Stop offset="0%" stopColor={color} stopOpacity={opacity} />
          <Stop offset="60%" stopColor={color} stopOpacity={opacity * 0.55} />
          <Stop offset="100%" stopColor={color} stopOpacity={0} />
        </RadialGradient>
      </Defs>
      <Circle cx={size / 2} cy={size / 2} r={size / 2} fill={`url(#${id})`} />
    </Svg>
  );
}

// Apparition en cascade (équivalent de l'animation "rise" du design)
function Reveal({ delay = 0, style, children }) {
  const anim = useRef(new Animated.Value(0)).current;
  useEffect(() => {
    Animated.timing(anim, {
      toValue: 1,
      duration: 650,
      delay,
      easing: Easing.bezier(0.22, 0.9, 0.3, 1),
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
            { translateY: anim.interpolate({ inputRange: [0, 1], outputRange: [18, 0] }) },
          ],
        },
      ]}
    >
      {children}
    </Animated.View>
  );
}

export default function LoginScreen({ onLogin, toast }) {
  const [role, setRole] = useState('client');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [pwVisible, setPwVisible] = useState(false);
  const [remember, setRemember] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [focused, setFocused] = useState(null);
  const [segWidth, setSegWidth] = useState(0);

  const thumbAnim = useRef(new Animated.Value(0)).current; // 0 = client, 1 = admin
  const shakeAnim = useRef(new Animated.Value(0)).current;

  const admin = role === 'admin';
  const P = PALETTES[role];
  const T = TXT[role];

  const pickRole = (r) => {
    setRole(r);
    setError(null);
    Animated.spring(thumbAnim, {
      toValue: r === 'admin' ? 1 : 0,
      friction: 7,
      tension: 70,
      useNativeDriver: true,
    }).start();
  };

  const showError = (msg) => {
    setError(msg);
    shakeAnim.setValue(0);
    Animated.timing(shakeAnim, {
      toValue: 1,
      duration: 500,
      easing: Easing.linear,
      useNativeDriver: true,
    }).start();
  };

  const login = async () => {
    if (!email.trim() || !password) {
      showError('Veuillez saisir votre email et votre mot de passe.');
      return;
    }
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email.trim())) {
      showError('Adresse email invalide.');
      return;
    }
    setError(null);
    setBusy(true);
    try {
      await api.login(email.trim(), password, role);
      setBusy(false);
      onLogin(role, email.trim());
    } catch (e) {
      if (e.status === 401 || e.status === 403) {
        setBusy(false);
        showError('Identifiants invalides. Vérifiez votre email et votre mot de passe, puis réessayez.');
      } else {
        // API injoignable — mode démo : on laisse passer (comme la maquette)
        setTimeout(() => {
          setBusy(false);
          toast.show('Mode démo — connexion simulée');
          onLogin(role, email.trim());
        }, 900);
      }
    }
  };

  const thumbTranslate = thumbAnim.interpolate({
    inputRange: [0, 1],
    outputRange: [0, Math.max(0, segWidth / 2 - 5)],
  });
  const shakeTranslate = shakeAnim.interpolate({
    inputRange: [0, 0.1, 0.3, 0.5, 0.7, 0.9, 1],
    outputRange: [0, -1, -4, -4, -4, -1, 0],
  });

  const fieldStyle = (key) => [
    styles.field,
    { backgroundColor: P.field, borderColor: focused === key ? P.accent : P.fieldLine },
    focused === key && { shadowColor: P.accent, shadowOpacity: 0.25, shadowRadius: 6, elevation: 2 },
  ];

  return (
    <SafeAreaView style={[styles.safe, { backgroundColor: P.bg }]}>
      <StatusBar style={admin ? 'light' : 'dark'} />

      {/* Orbes d'ambiance */}
      <Orb id={`orbA-${role}`} size={260} color={P.orbs[0][0]} opacity={P.orbs[0][1]} style={{ top: -90, right: -70 }} />
      <Orb id={`orbB-${role}`} size={220} color={P.orbs[1][0]} opacity={P.orbs[1][1]} style={{ bottom: 60, left: -90 }} />
      <Orb id={`orbC-${role}`} size={180} color={P.orbs[2][0]} opacity={P.orbs[2][1]} style={{ bottom: -70, right: -40 }} />

      <KeyboardAvoidingView
        style={styles.flex}
        behavior={Platform.OS === 'ios' ? 'padding' : undefined}
      >
        <ScrollView
          contentContainerStyle={styles.scroll}
          keyboardShouldPersistTaps="handled"
          showsVerticalScrollIndicator={false}
        >
          {/* Logo */}
          <Reveal delay={50} style={styles.brand}>
            <View style={[styles.mark, { backgroundColor: P.bgSoft, borderColor: P.fieldLine }]}>
              <LogoMark size={44} />
            </View>
            <Text style={[styles.wordmark, { color: P.ink }]}>HNCD</Text>
            <Text style={[styles.commerce, { color: P.muted }]}>COMMERCE</Text>
          </Reveal>

          {/* Titre */}
          <Reveal delay={150} style={styles.heading}>
            <Text style={[styles.title, { color: P.ink }]}>Connexion</Text>
            <Text style={[styles.subtitle, { color: P.muted }]}>{T.subtitle}</Text>
          </Reveal>

          {/* Sélecteur de rôle */}
          <Reveal delay={250}>
            <View
              style={[styles.roles, { backgroundColor: P.segBg }]}
              onLayout={(e) => setSegWidth(e.nativeEvent.layout.width)}
            >
              {segWidth > 0 && (
                <Animated.View
                  style={[
                    styles.thumb,
                    {
                      width: segWidth / 2 - 5,
                      backgroundColor: P.thumb,
                      transform: [{ translateX: thumbTranslate }],
                    },
                  ]}
                />
              )}
              <TouchableOpacity
                style={styles.roleBtn}
                onPress={() => pickRole('client')}
                activeOpacity={0.8}
              >
                <IconBag color={!admin ? P.thumbInk : P.muted} />
                <Text style={[styles.roleText, { color: !admin ? P.thumbInk : P.muted }]}>Client</Text>
              </TouchableOpacity>
              <TouchableOpacity
                style={styles.roleBtn}
                onPress={() => pickRole('admin')}
                activeOpacity={0.8}
              >
                <IconShieldCheck color={admin ? P.thumbInk : P.muted} />
                <Text style={[styles.roleText, { color: admin ? P.thumbInk : P.muted }]}>
                  Administrateur
                </Text>
              </TouchableOpacity>
            </View>
          </Reveal>

          {/* Portée du rôle */}
          <Reveal delay={350}>
            <Text style={[styles.scope, { color: P.muted }]}>
              {T.scope.map((s, i) => (
                <Text key={s}>
                  {i > 0 && <Text style={{ color: P.accent }}>  •  </Text>}
                  {s}
                </Text>
              ))}
            </Text>
          </Reveal>

          {/* Erreur */}
          {!!error && (
            <Animated.View
              style={[
                styles.error,
                {
                  backgroundColor: P.errorBg,
                  borderColor: P.errorLine,
                  transform: [{ translateX: shakeTranslate }],
                },
              ]}
            >
              <IconAlertRound color={P.errorInk} />
              <Text style={[styles.errorText, { color: P.errorInk }]}>{error}</Text>
            </Animated.View>
          )}

          {/* Champs */}
          <Reveal delay={350} style={styles.form}>
            <View style={fieldStyle('email')}>
              <View style={styles.ico}>
                <IconMail color={focused === 'email' ? P.accent : P.muted} />
              </View>
              <TextInput
                style={[styles.input, { color: P.ink }]}
                value={email}
                onChangeText={(v) => {
                  setEmail(v);
                  setError(null);
                }}
                placeholder="Adresse email"
                placeholderTextColor={P.muted}
                keyboardType="email-address"
                autoCapitalize="none"
                autoCorrect={false}
                onFocus={() => setFocused('email')}
                onBlur={() => setFocused(null)}
              />
            </View>

            <View style={fieldStyle('pw')}>
              <View style={styles.ico}>
                <IconLock color={focused === 'pw' ? P.accent : P.muted} />
              </View>
              <TextInput
                style={[styles.input, { color: P.ink }]}
                value={password}
                onChangeText={(v) => {
                  setPassword(v);
                  setError(null);
                }}
                placeholder="Mot de passe"
                placeholderTextColor={P.muted}
                secureTextEntry={!pwVisible}
                onFocus={() => setFocused('pw')}
                onBlur={() => setFocused(null)}
              />
              <TouchableOpacity
                style={styles.eye}
                onPress={() => setPwVisible((v) => !v)}
                hitSlop={8}
              >
                {pwVisible ? <IconEyeOff color={P.muted} /> : <IconEye color={P.muted} />}
              </TouchableOpacity>
            </View>
          </Reveal>

          {/* Options */}
          <Reveal delay={450} style={styles.options}>
            <TouchableOpacity
              style={styles.rememberRow}
              onPress={() => setRemember((r) => !r)}
              activeOpacity={0.7}
            >
              <View
                style={[
                  styles.checkbox,
                  { borderColor: P.fieldLine, backgroundColor: P.field },
                  remember && { backgroundColor: P.accent, borderColor: P.accent },
                ]}
              >
                {remember && (
                  <Svg width={11} height={11} viewBox="0 0 24 24" stroke="#fff" strokeWidth={3.5} {...stroke}>
                    <Path d="m4.5 12.5 5 5 10-11" />
                  </Svg>
                )}
              </View>
              <Text style={[styles.rememberText, { color: P.muted }]}>Se souvenir de moi</Text>
            </TouchableOpacity>
            <TouchableOpacity
              onPress={() => toast.show('Un lien de réinitialisation vous sera envoyé par email.')}
            >
              <Text style={[styles.link, { color: P.accent }]}>Mot de passe oublié ?</Text>
            </TouchableOpacity>
          </Reveal>

          {/* Bouton principal */}
          <Reveal delay={450}>
            <TouchableOpacity
              style={[
                styles.cta,
                { backgroundColor: P.accent, shadowColor: P.accent },
                busy && { opacity: 0.75 },
              ]}
              onPress={login}
              disabled={busy}
              activeOpacity={0.85}
            >
              {busy ? (
                <ActivityIndicator size="small" color={P.accentInk} />
              ) : (
                <>
                  <Text style={[styles.ctaText, { color: P.accentInk }]}>{T.cta}</Text>
                  <IconArrow color={P.accentInk} />
                </>
              )}
            </TouchableOpacity>
          </Reveal>

          {/* Pied de page */}
          <Reveal delay={550} style={styles.foot}>
            {admin ? (
              <View style={styles.adminNote}>
                <IconLock size={14} color={P.muted} />
                <Text style={[styles.footText, { color: P.muted }]}>
                  Accès réservé — contactez votre administrateur système
                </Text>
              </View>
            ) : (
              <Text style={[styles.footText, { color: P.muted }]}>
                Nouveau ici ?{' '}
                <Text
                  style={[styles.link, { color: P.accent }]}
                  onPress={() => toast.show('Inscription client à venir.')}
                >
                  Créer un compte client
                </Text>
              </Text>
            )}
          </Reveal>
        </ScrollView>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: {
    flex: 1,
    paddingTop: Platform.OS === 'android' ? RNStatusBar.currentHeight : 0,
  },
  flex: { flex: 1 },
  scroll: { flexGrow: 1, paddingHorizontal: 28, paddingTop: 20, paddingBottom: 26 },
  orb: { position: 'absolute' },
  brand: { alignItems: 'center', marginTop: 10 },
  mark: {
    width: 76,
    height: 76,
    borderRadius: 24,
    borderWidth: 1,
    alignItems: 'center',
    justifyContent: 'center',
  },
  wordmark: { marginTop: 14, fontSize: 24, fontWeight: '800', letterSpacing: -0.5, lineHeight: 26 },
  commerce: { fontSize: 10, fontWeight: '700', letterSpacing: 6, marginTop: 6, marginRight: -6 },
  heading: { alignItems: 'center', marginTop: 22 },
  title: { fontSize: 26, fontWeight: '800', letterSpacing: -0.3 },
  subtitle: { marginTop: 6, fontSize: 14, textAlign: 'center', minHeight: 34 },
  roles: {
    marginTop: 20,
    borderRadius: 18,
    padding: 5,
    flexDirection: 'row',
  },
  thumb: {
    position: 'absolute',
    top: 5,
    left: 5,
    bottom: 5,
    borderRadius: 14,
    shadowColor: '#190A2D',
    shadowOpacity: 0.18,
    shadowRadius: 14,
    shadowOffset: { width: 0, height: 4 },
    elevation: 3,
  },
  roleBtn: {
    flex: 1,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 7,
    paddingVertical: 11,
    borderRadius: 14,
  },
  roleText: { fontSize: 14, fontWeight: '700' },
  scope: {
    marginTop: 10,
    textAlign: 'center',
    fontSize: 12,
    fontWeight: '600',
    letterSpacing: 0.3,
  },
  error: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: 10,
    borderWidth: 1,
    borderRadius: 14,
    paddingHorizontal: 14,
    paddingVertical: 11,
    marginTop: 18,
  },
  errorText: { flex: 1, fontSize: 12.5, fontWeight: '600', lineHeight: 17 },
  form: { marginTop: 22, gap: 14 },
  field: {
    flexDirection: 'row',
    alignItems: 'center',
    borderWidth: 1.5,
    borderRadius: 16,
  },
  ico: { marginLeft: 15 },
  input: { flex: 1, paddingHorizontal: 14, paddingVertical: 15, fontSize: 15 },
  eye: { paddingHorizontal: 14, paddingVertical: 10 },
  options: {
    marginTop: 14,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  rememberRow: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  checkbox: {
    width: 19,
    height: 19,
    borderRadius: 6,
    borderWidth: 1.5,
    alignItems: 'center',
    justifyContent: 'center',
  },
  rememberText: { fontSize: 13, fontWeight: '600' },
  link: { fontSize: 13, fontWeight: '700' },
  cta: {
    marginTop: 14,
    borderRadius: 18,
    paddingVertical: 16,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 10,
    shadowOpacity: 0.45,
    shadowRadius: 12,
    shadowOffset: { width: 0, height: 10 },
    elevation: 5,
  },
  ctaText: { fontSize: 16, fontWeight: '800', letterSpacing: 0.2 },
  foot: { marginTop: 'auto', paddingTop: 22, alignItems: 'center' },
  adminNote: { flexDirection: 'row', alignItems: 'center', gap: 7 },
  footText: { fontSize: 13, textAlign: 'center' },
});
