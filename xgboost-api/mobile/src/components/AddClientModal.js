import React, { useState } from 'react';
import {
  KeyboardAvoidingView,
  Modal,
  Platform,
  ScrollView,
  StyleSheet,
  Text,
  TouchableOpacity,
  View,
} from 'react-native';
import { useAdminPalette } from '../adminTheme';
import { colors } from '../theme';
import { Field, PrimaryButton, SegmentPicker } from './ui';

const EMPTY = {
  name: '',
  email: '',
  phone: '',
  region: '',
  segment: 'B2C',
  customerType: 'new',
  totalPurchases: '',
};

// Formulaire d'ajout — même payload que le web (clients.js)
export default function AddClientModal({ visible, onClose, onSubmit }) {
  const P = useAdminPalette();
  const [f, setF] = useState(EMPTY);
  const set = (key) => (value) => setF((prev) => ({ ...prev, [key]: value }));

  const submit = () => {
    const payload = {
      name: f.name,
      email: f.email,
      phone: f.phone,
      region: f.region,
      segment: f.segment,
      customerType: f.customerType,
      totalPurchases: parseFloat(f.totalPurchases) || 0,
    };
    onSubmit(payload, () => setF(EMPTY));
  };

  return (
    <Modal visible={visible} animationType="slide" transparent onRequestClose={onClose}>
      <KeyboardAvoidingView
        behavior={Platform.OS === 'ios' ? 'padding' : undefined}
        style={styles.backdrop}
      >
        <View style={[styles.sheet, P && { backgroundColor: P.bgSoft }]}>
          <View style={[styles.handle, P && { backgroundColor: P.cardLine }]} />
          <View style={styles.headerRow}>
            <Text style={[styles.title, P && { color: P.ink }]}>Nouveau client</Text>
            <TouchableOpacity onPress={onClose} hitSlop={12}>
              <Text style={[styles.close, P && { color: P.muted }]}>✕</Text>
            </TouchableOpacity>
          </View>

          <ScrollView showsVerticalScrollIndicator={false} keyboardShouldPersistTaps="handled">
            <Field label="Nom complet" value={f.name} onChangeText={set('name')} placeholder="Ex: Ahmed Ben Ali" />
            <Field label="Email" value={f.email} onChangeText={set('email')} keyboardType="email-address" autoCapitalize="none" placeholder="client@email.com" />
            <View style={styles.row}>
              <Field label="Téléphone" value={f.phone} onChangeText={set('phone')} keyboardType="phone-pad" placeholder="+216 ..." />
              <Field label="Région" value={f.region} onChangeText={set('region')} placeholder="Ex: Tunis" />
            </View>
            <SegmentPicker
              label="Segment"
              options={[
                { value: 'B2C', label: 'B2C — Particulier' },
                { value: 'B2B', label: 'B2B — Entreprise' },
              ]}
              value={f.segment}
              onChange={set('segment')}
            />
            <SegmentPicker
              label="Type de client"
              options={[
                { value: 'new', label: 'Nouveau' },
                { value: 'returning', label: 'Fidèle' },
              ]}
              value={f.customerType}
              onChange={set('customerType')}
            />
            <Field label="Total des achats" value={f.totalPurchases} onChangeText={set('totalPurchases')} keyboardType="numeric" placeholder="0.00" />

            <PrimaryButton title="Ajouter le client" onPress={submit} style={styles.submit} />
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
});
