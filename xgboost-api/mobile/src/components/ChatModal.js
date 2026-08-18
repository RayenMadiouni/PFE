import React, { useEffect, useRef, useState } from 'react';
import {
  KeyboardAvoidingView,
  Modal,
  Platform,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  TouchableOpacity,
  View,
} from 'react-native';
import Svg, { Defs, LinearGradient, Rect, Stop } from 'react-native-svg';
import { chargerHistorique, envoyerMessage, nouvelleConversation } from '../api/chatApi';
import { CLIENT_PALETTES } from '../clientTheme';
import { botReply } from '../data/demo';
import { IconBot, IconClose, IconRefresh, IconSend } from './icons';

const QUICKIES = [
  { label: 'Nos promos', q: 'Quelles sont les promotions ?' },
  { label: 'Chercher un produit', q: "Je cherche de l'huile d'olive" },
  { label: 'Suivre ma commande', q: 'Où en est ma commande ?' },
  { label: 'Idée cadeau', q: 'Une idée de cadeau ?' },
];

// Avatar du bot : dégradé azur du design
function BotAvatar({ size = 38 }) {
  return (
    <View style={{ width: size, height: size, borderRadius: 13, overflow: 'hidden' }}>
      <Svg style={StyleSheet.absoluteFill}>
        <Defs>
          <LinearGradient id="botgrad" x1="0" y1="0" x2="1" y2="1">
            <Stop offset="0" stopColor="#2B9FE0" />
            <Stop offset="1" stopColor="#1B7BB8" />
          </LinearGradient>
        </Defs>
        <Rect width="100%" height="100%" fill="url(#botgrad)" />
      </Svg>
      <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center' }}>
        <IconBot size={18} color="#fff" />
      </View>
    </View>
  );
}

// ——— Rendu « Markdown léger » des réponses du bot ———
// L'agent RAG structure ses réponses (gras **…**, listes à puces « - »,
// listes numérotées) : on les met en forme nativement au lieu d'afficher
// les astérisques bruts.

// Texte avec segments **gras** ; si les ** ne sont pas appariés, texte brut.
function InlineMd({ text, baseStyle }) {
  const parts = String(text).split('**');
  if (parts.length < 3 || parts.length % 2 === 0) {
    return <Text style={baseStyle}>{text}</Text>;
  }
  return (
    <Text style={baseStyle}>
      {parts.map((p, i) =>
        i % 2 === 1 ? (
          <Text key={i} style={styles.mdBold}>
            {p}
          </Text>
        ) : (
          p
        )
      )}
    </Text>
  );
}

function BotMessage({ text, P }) {
  const lines = String(text).replace(/\r/g, '').split('\n');
  return (
    <View style={styles.mdBlock}>
      {lines.map((raw, i) => {
        const line = raw.trimEnd();
        if (!line.trim()) return <View key={i} style={styles.mdGap} />;
        const bullet = line.match(/^\s*[-•*]\s+(.*)$/);
        const num = line.match(/^\s*(\d+)[.)]\s+(.*)$/);
        const head = line.match(/^\s*#{1,3}\s+(.*)$/);
        if (head) {
          return (
            <InlineMd
              key={i}
              text={head[1]}
              baseStyle={[styles.mdHeading, { color: P.ink }]}
            />
          );
        }
        if (bullet || num) {
          return (
            <View key={i} style={styles.mdRow}>
              <Text style={[styles.mdMarker, { color: P.accent }]}>
                {bullet ? '•' : `${num[1]}.`}
              </Text>
              <InlineMd
                text={bullet ? bullet[1] : num[2]}
                baseStyle={[styles.bubbleText, styles.mdRowText, { color: P.ink }]}
              />
            </View>
          );
        }
        return (
          <InlineMd
            key={i}
            text={line}
            baseStyle={[styles.bubbleText, { color: P.ink }]}
          />
        );
      })}
    </View>
  );
}

// Conseiller virtuel de l'Espace Client — design « Boutique HNCDCOMMERCE ».
// Branché sur l'API Chatbot RAG (POST /api/v1/chat, session gérée côté
// serveur). Si l'API est injoignable, repli sur les réponses locales
// basées sur le catalogue.
export default function ChatModal({
  visible,
  onClose,
  userName = 'Client',
  products = [],
  palette,
}) {
  const P = palette || CLIENT_PALETTES.light;

  const greeting = {
    who: 'bot',
    text: `Bonjour ${userName} 👋 Je suis votre conseiller. Je peux vous aider à trouver un produit, vérifier un stock ou suivre une commande.`,
  };

  const [messages, setMessages] = useState([greeting]);
  const [input, setInput] = useState('');
  const [typing, setTyping] = useState(false);
  const [sending, setSending] = useState(false);
  const [localMode, setLocalMode] = useState(false);
  const scrollRef = useRef(null);
  const loadedRef = useRef(false);

  const scrollDown = () =>
    setTimeout(() => scrollRef.current?.scrollToEnd({ animated: true }), 80);

  // À l'ouverture : recharger la conversation depuis le serveur RAG
  useEffect(() => {
    if (!visible || loadedRef.current) return;
    loadedRef.current = true;
    (async () => {
      try {
        const echanges = await chargerHistorique();
        if (echanges.length) {
          const restored = [greeting];
          echanges.forEach((e) => {
            restored.push({ who: 'user', text: e.client });
            restored.push({ who: 'bot', text: e.assistant });
          });
          setMessages(restored);
          scrollDown();
        }
        setLocalMode(false);
      } catch (e) {
        setLocalMode(true);
      }
    })();
  }, [visible]);

  const send = async (text) => {
    const t = (text || '').trim();
    if (!t || sending) return;
    setMessages((m) => [...m, { who: 'user', text: t }]);
    setSending(true);
    setTyping(true);
    scrollDown();
    try {
      // Chatbot RAG (agent : recherche hybride, fiche produit, FAQ…)
      const reponse = await envoyerMessage(t);
      setMessages((m) => [...m, { who: 'bot', text: reponse }]);
      setLocalMode(false);
    } catch (e) {
      // API RAG injoignable → réponses locales basées sur le catalogue
      setLocalMode(true);
      setMessages((m) => [...m, { who: 'bot', text: botReply(t, products) }]);
    }
    setTyping(false);
    setSending(false);
    scrollDown();
  };

  const resetConversation = async () => {
    try {
      await nouvelleConversation();
    } catch (e) {
      // même hors ligne, on repart sur une conversation vide côté app
    }
    setMessages([greeting]);
  };

  return (
    <Modal visible={visible} animationType="slide" onRequestClose={onClose}>
      <KeyboardAvoidingView
        style={[styles.container, { backgroundColor: P.bg }]}
        behavior={Platform.OS === 'ios' ? 'padding' : undefined}
      >
        <View
          style={[styles.header, { backgroundColor: P.bgSoft, borderBottomColor: P.cardLine }]}
        >
          <BotAvatar />
          <View style={{ flex: 1 }}>
            <Text style={[styles.headerTitle, { color: P.ink }]}>Conseiller HNCD</Text>
            <View style={styles.onlineRow}>
              <View
                style={[styles.onlineDot, { backgroundColor: localMode ? P.warn : P.ok }]}
              />
              <Text style={[styles.onlineText, { color: localMode ? P.warn : P.ok }]}>
                {localMode ? 'Mode local (IA hors ligne)' : 'En ligne — connecté au catalogue'}
              </Text>
            </View>
          </View>
          <TouchableOpacity
            style={[styles.headerBtn, { backgroundColor: P.field }]}
            onPress={resetConversation}
            hitSlop={8}
          >
            <IconRefresh color={P.muted} />
          </TouchableOpacity>
          <TouchableOpacity
            style={[styles.headerBtn, { backgroundColor: P.field }]}
            onPress={onClose}
            hitSlop={8}
          >
            <IconClose color={P.muted} />
          </TouchableOpacity>
        </View>

        <ScrollView
          ref={scrollRef}
          style={styles.messages}
          contentContainerStyle={styles.messagesContent}
        >
          {messages.map((m, i) => (
            <View
              key={i}
              style={[styles.bubbleRow, m.who === 'user' ? styles.bubbleRowUser : null]}
            >
              <View
                style={[
                  styles.bubble,
                  m.who === 'user'
                    ? [styles.bubbleUser, { backgroundColor: P.accent }]
                    : [styles.bubbleBot, { backgroundColor: P.bgSoft, borderColor: P.cardLine }],
                ]}
              >
                {m.who === 'user' ? (
                  <Text style={[styles.bubbleText, { color: P.accentInk }]}>
                    {m.text}
                  </Text>
                ) : (
                  <BotMessage text={m.text} P={P} />
                )}
              </View>
            </View>
          ))}
          {typing && (
            <View style={styles.bubbleRow}>
              <View
                style={[
                  styles.bubble,
                  styles.bubbleBot,
                  { backgroundColor: P.bgSoft, borderColor: P.cardLine },
                ]}
              >
                <Text style={[styles.typingDots, { color: P.muted }]}>• • •</Text>
              </View>
            </View>
          )}
        </ScrollView>

        <View
          style={[styles.footer, { backgroundColor: P.bgSoft, borderTopColor: P.cardLine }]}
        >
          <ScrollView horizontal showsHorizontalScrollIndicator={false} style={styles.quickies}>
            {QUICKIES.map((q) => (
              <TouchableOpacity
                key={q.label}
                style={[styles.quickie, { borderColor: P.accent }, sending && { opacity: 0.5 }]}
                onPress={() => send(q.q)}
                disabled={sending}
                activeOpacity={0.7}
              >
                <Text style={[styles.quickieText, { color: P.accentDeep }]}>{q.label}</Text>
              </TouchableOpacity>
            ))}
          </ScrollView>
          <View style={styles.inputRow}>
            <TextInput
              style={[
                styles.input,
                { backgroundColor: P.field, borderColor: P.fieldLine, color: P.ink },
              ]}
              value={input}
              onChangeText={setInput}
              placeholder={sending ? 'Réponse en cours…' : 'Écrivez votre message…'}
              placeholderTextColor={P.muted}
              editable={!sending}
              onSubmitEditing={() => {
                send(input);
                setInput('');
              }}
              returnKeyType="send"
            />
            <TouchableOpacity
              style={[styles.sendBtn, { backgroundColor: P.accent }, sending && { opacity: 0.5 }]}
              onPress={() => {
                send(input);
                setInput('');
              }}
              disabled={sending}
              activeOpacity={0.8}
            >
              <IconSend color={P.accentInk} />
            </TouchableOpacity>
          </View>
        </View>
      </KeyboardAvoidingView>
    </Modal>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1 },
  header: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    paddingHorizontal: 16,
    paddingVertical: 14,
    paddingTop: Platform.OS === 'android' ? 40 : 54,
    borderBottomWidth: 1,
  },
  headerTitle: { fontSize: 14, fontWeight: '800' },
  onlineRow: { flexDirection: 'row', alignItems: 'center', gap: 5, marginTop: 2 },
  onlineDot: { width: 7, height: 7, borderRadius: 4 },
  onlineText: { fontSize: 10.5, fontWeight: '600' },
  headerBtn: {
    width: 32,
    height: 32,
    borderRadius: 11,
    alignItems: 'center',
    justifyContent: 'center',
  },
  messages: { flex: 1 },
  messagesContent: { padding: 14, gap: 10 },
  bubbleRow: { flexDirection: 'row', justifyContent: 'flex-start' },
  bubbleRowUser: { justifyContent: 'flex-end' },
  bubble: {
    maxWidth: '86%',
    paddingHorizontal: 13,
    paddingVertical: 10,
    borderRadius: 16,
  },
  bubbleBot: { borderWidth: 1, borderBottomLeftRadius: 5 },
  bubbleUser: { borderBottomRightRadius: 5 },
  bubbleText: { fontSize: 13, lineHeight: 19 },
  mdBlock: { gap: 3 },
  mdGap: { height: 5 },
  mdHeading: { fontSize: 13.5, fontWeight: '800', lineHeight: 20 },
  mdRow: { flexDirection: 'row', gap: 7, paddingRight: 4 },
  mdMarker: { fontSize: 13, lineHeight: 19, fontWeight: '800' },
  mdRowText: { flex: 1 },
  mdBold: { fontWeight: '800' },
  typingDots: { fontSize: 13, letterSpacing: 2 },
  footer: {
    borderTopWidth: 1,
    padding: 12,
    paddingBottom: Platform.OS === 'ios' ? 24 : 12,
    gap: 9,
  },
  quickies: { flexGrow: 0 },
  quickie: {
    paddingHorizontal: 12,
    paddingVertical: 7,
    borderRadius: 99,
    borderWidth: 1,
    backgroundColor: 'transparent',
    marginRight: 6,
  },
  quickieText: { fontSize: 11.5, fontWeight: '700' },
  inputRow: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  input: {
    flex: 1,
    fontSize: 13,
    borderWidth: 1.5,
    borderRadius: 99,
    paddingHorizontal: 14,
    paddingVertical: 10,
  },
  sendBtn: {
    width: 42,
    height: 42,
    borderRadius: 21,
    alignItems: 'center',
    justifyContent: 'center',
  },
});
