import { StatusBar } from 'expo-status-bar';
import React, { useState } from 'react';
import {
  Platform,
  SafeAreaView,
  StatusBar as RNStatusBar,
  StyleSheet,
  Text,
  TouchableOpacity,
  View,
} from 'react-native';
import { ADMIN_PALETTES, AdminThemeContext } from './src/adminTheme';
import {
  IconBag,
  IconMoon,
  IconShieldCheck,
  IconSun,
  LogoMark,
} from './src/components/brand';
import { IconDashboard, IconLogout, IconUsers } from './src/components/icons';
import { useToast } from './src/hooks/useToast';
import ClientsScreen from './src/screens/ClientsScreen';
import DashboardScreen from './src/screens/DashboardScreen';
import EspaceClientScreen from './src/screens/EspaceClientScreen';
import LoginScreen from './src/screens/LoginScreen';
import ProductsScreen from './src/screens/ProductsScreen';
import ValidationScreen from './src/screens/ValidationScreen';
import { colors } from './src/theme';

const ADMIN_TABS = [
  { key: 'dashboard', label: 'Dashboard', Icon: IconDashboard, Screen: DashboardScreen },
  { key: 'products', label: 'Produits', Icon: IconBag, Screen: ProductsScreen },
  { key: 'clients', label: 'Clients', Icon: IconUsers, Screen: ClientsScreen },
  { key: 'validation', label: 'Validation', Icon: IconShieldCheck, Screen: ValidationScreen },
];

export default function App() {
  // route : 'login' | 'admin' | 'client'
  const [route, setRoute] = useState('login');
  const [userEmail, setUserEmail] = useState('');
  const [activeTab, setActiveTab] = useState('dashboard');
  // Mode d'affichage de l'espace admin (design HNCDCOMMERCE : prune sombre par défaut)
  const [adminMode, setAdminMode] = useState('dark');
  const toast = useToast();

  const handleLogin = (role, email) => {
    setUserEmail(email);
    setActiveTab('dashboard');
    setRoute(role === 'admin' ? 'admin' : 'client');
  };

  const handleLogout = () => {
    setRoute('login');
    setUserEmail('');
  };

  if (route === 'login') {
    // Le LoginScreen gère lui-même SafeAreaView, fond et barre de statut
    // (le thème complet bascule selon le rôle choisi : clair ↔ sombre).
    return (
      <View style={{ flex: 1 }}>
        <LoginScreen onLogin={handleLogin} toast={toast} />
        {toast.toast}
      </View>
    );
  }

  if (route === 'client') {
    // L'EspaceClientScreen gère lui-même SafeAreaView, fond et barre de
    // statut (mode clair azur par défaut, sombre prune basculable).
    return (
      <View style={{ flex: 1 }}>
        <EspaceClientScreen onLogout={handleLogout} toast={toast} userEmail={userEmail} />
        {toast.toast}
      </View>
    );
  }

  // —— Espace administrateur (design HNCDCOMMERCE) ——
  const P = ADMIN_PALETTES[adminMode];
  const { Screen } = ADMIN_TABS.find((t) => t.key === activeTab);

  return (
    <AdminThemeContext.Provider value={P}>
      <SafeAreaView style={[styles.safe, { backgroundColor: P.bg }]}>
        <StatusBar style={adminMode === 'dark' ? 'light' : 'dark'} />

        {/* Barre d'application */}
        <View style={styles.appBar}>
          <View style={[styles.mark, { backgroundColor: P.bgSoft, borderColor: P.cardLine }]}>
            <LogoMark size={24} />
          </View>
          <View style={{ flex: 1 }}>
            <Text style={[styles.appTitle, { color: P.ink }]}>HNCD</Text>
            <Text style={[styles.appSub, { color: P.muted }]}>COMMERCE</Text>
          </View>
          <View style={[styles.mlChip, { backgroundColor: P.card, borderColor: P.cardLine }]}>
            <View style={[styles.led, { backgroundColor: P.ok }]} />
            <Text style={[styles.mlText, { color: P.ink }]}>API ML</Text>
          </View>
          <TouchableOpacity
            style={[styles.squareBtn, { backgroundColor: P.card, borderColor: P.cardLine }]}
            onPress={() => setAdminMode((m) => (m === 'dark' ? 'light' : 'dark'))}
            hitSlop={6}
          >
            {adminMode === 'dark' ? <IconSun color={P.muted} /> : <IconMoon color={P.muted} />}
          </TouchableOpacity>
          <TouchableOpacity
            style={[styles.squareBtn, { backgroundColor: P.card, borderColor: P.cardLine }]}
            onPress={handleLogout}
            hitSlop={6}
          >
            <IconLogout color={P.muted} />
          </TouchableOpacity>
        </View>

        <View style={{ flex: 1 }}>
          <Screen toast={toast} />
        </View>

        {/* Navigation basse */}
        <View style={[styles.tabBar, { backgroundColor: P.bgSoft, borderTopColor: P.cardLine }]}>
          {ADMIN_TABS.map(({ key, label, Icon }) => {
            const active = key === activeTab;
            const tint = active ? P.accent : P.muted;
            return (
              <TouchableOpacity
                key={key}
                style={styles.tab}
                onPress={() => setActiveTab(key)}
                activeOpacity={0.7}
              >
                <View
                  style={[
                    styles.tabInd,
                    { backgroundColor: active ? P.accent : 'transparent' },
                  ]}
                />
                <Icon size={19} color={tint} />
                <Text style={[styles.tabLabel, { color: tint }]}>{label}</Text>
              </TouchableOpacity>
            );
          })}
        </View>

        {toast.toast}
      </SafeAreaView>
    </AdminThemeContext.Provider>
  );
}

const styles = StyleSheet.create({
  safe: {
    flex: 1,
    backgroundColor: colors.bg,
    paddingTop: Platform.OS === 'android' ? RNStatusBar.currentHeight : 0,
  },
  appBar: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    paddingHorizontal: 16,
    paddingVertical: 10,
  },
  mark: {
    width: 38,
    height: 38,
    borderRadius: 12,
    borderWidth: 1,
    alignItems: 'center',
    justifyContent: 'center',
  },
  appTitle: { fontSize: 15, fontWeight: '800', letterSpacing: -0.2, lineHeight: 17 },
  appSub: { fontSize: 9, fontWeight: '700', letterSpacing: 3.5 },
  mlChip: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 7,
    borderWidth: 1,
    borderRadius: 99,
    paddingHorizontal: 11,
    paddingVertical: 7,
  },
  led: { width: 8, height: 8, borderRadius: 4 },
  mlText: { fontSize: 11, fontWeight: '700' },
  squareBtn: {
    width: 34,
    height: 34,
    borderRadius: 12,
    borderWidth: 1,
    alignItems: 'center',
    justifyContent: 'center',
  },
  tabBar: {
    flexDirection: 'row',
    borderTopWidth: 1,
    paddingHorizontal: 14,
    paddingTop: 0,
    paddingBottom: Platform.OS === 'ios' ? 8 : 12,
  },
  tab: { flex: 1, alignItems: 'center', gap: 4, paddingTop: 0, paddingBottom: 4 },
  tabInd: {
    width: 26,
    height: 3,
    borderRadius: 2,
    marginBottom: 5,
  },
  tabLabel: { fontSize: 10, fontWeight: '700' },
});
