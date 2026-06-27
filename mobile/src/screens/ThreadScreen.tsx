import { useFocusEffect, useRoute } from '@react-navigation/native';
import React, { useCallback, useRef, useState } from 'react';
import {
  FlatList,
  KeyboardAvoidingView,
  Platform,
  Pressable,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { api, Message } from '../api';
import { useAuth } from '../auth';
import { Backdrop } from '../components';
import { timeAgo } from '../format';
import { colors, fonts, radius, space, type } from '../theme';

export default function ThreadScreen() {
  const route = useRoute<any>();
  const { me } = useAuth();
  const id: string = route.params.id;
  const [messages, setMessages] = useState<Message[]>([]);
  const [text, setText] = useState('');
  const listRef = useRef<FlatList>(null);

  const load = useCallback(async () => {
    try {
      setMessages(await api.messages(id));
    } catch {
      // ignore
    }
  }, [id]);

  useFocusEffect(useCallback(() => { load(); }, [load]));

  const send = async () => {
    const body = text.trim();
    if (!body) return;
    setText('');
    try {
      await api.postMessage(id, body);
      await load();
      listRef.current?.scrollToEnd({ animated: true });
    } catch {
      // ignore
    }
  };

  return (
    <SafeAreaView style={{ flex: 1, backgroundColor: colors.bg }} edges={['bottom']}>
      <Backdrop />
      <KeyboardAvoidingView
        style={{ flex: 1 }}
        behavior={Platform.OS === 'ios' ? 'padding' : undefined}
        keyboardVerticalOffset={90}
      >
        <FlatList
          ref={listRef}
          data={messages}
          keyExtractor={(m) => m.id}
          contentContainerStyle={{ padding: space.lg, flexGrow: 1 }}
          onContentSizeChange={() => listRef.current?.scrollToEnd({ animated: false })}
          ListEmptyComponent={
            <Text style={{ color: colors.inkFaint, textAlign: 'center', marginTop: space.xxl }}>
              Say hi 👋
            </Text>
          }
          renderItem={({ item }) => {
            const mine = item.user_id === me?.id;
            return (
              <View style={[styles.row, { alignItems: mine ? 'flex-end' : 'flex-start' }]}>
                {!mine && (
                  <Text style={styles.author}>{item.author_display_name ?? 'Someone'}</Text>
                )}
                <View style={[styles.bubble, mine ? styles.mine : styles.theirs]}>
                  <Text style={{ ...type.body, color: mine ? colors.onAccent : colors.ink }}>{item.body}</Text>
                </View>
                <Text style={styles.time}>{timeAgo(item.created_at)}</Text>
              </View>
            );
          }}
        />
        <View style={styles.composer}>
          <TextInput
            style={styles.input}
            placeholder="Message"
            placeholderTextColor={colors.inkFaint}
            value={text}
            onChangeText={setText}
            onSubmitEditing={send}
            returnKeyType="send"
          />
          <Pressable onPress={send} style={styles.sendBtn}>
            <Text style={{ color: colors.onAccent, fontFamily: fonts.sansBold, fontSize: 18 }}>↑</Text>
          </Pressable>
        </View>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  row: { marginBottom: space.md, maxWidth: '85%' },
  author: { ...type.caption, color: colors.inkFaint, marginBottom: 2, marginLeft: space.sm },
  bubble: { paddingHorizontal: space.md, paddingVertical: space.sm, borderRadius: radius.lg },
  mine: { backgroundColor: colors.accent, borderBottomRightRadius: 4 },
  theirs: { backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.line, borderBottomLeftRadius: 4 },
  time: { ...type.caption, color: colors.inkFaint, marginTop: 2, marginHorizontal: space.sm },
  composer: {
    flexDirection: 'row',
    padding: space.md,
    gap: space.sm,
    borderTopWidth: 1,
    borderTopColor: colors.line,
    backgroundColor: colors.bg,
  },
  input: {
    flex: 1,
    backgroundColor: colors.surface,
    borderRadius: radius.pill,
    paddingHorizontal: space.md,
    paddingVertical: space.sm,
    borderWidth: 1,
    borderColor: colors.line,
    ...type.body,
    color: colors.ink,
  },
  sendBtn: {
    width: 44,
    height: 44,
    borderRadius: 22,
    backgroundColor: colors.accent,
    alignItems: 'center',
    justifyContent: 'center',
  },
});
