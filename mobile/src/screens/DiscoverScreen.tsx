import { useFocusEffect, useNavigation } from '@react-navigation/native';
import React, { useCallback, useState } from 'react';
import { FlatList, Pressable, RefreshControl, ScrollView, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { api, FeedCard } from '../api';
import { useAuth } from '../auth';
import { Backdrop, FadeIn, Pill } from '../components';
import { categoryEmoji, whenLabel } from '../format';
import { colors, fonts, radius, space, type } from '../theme';

const WHENS = [
  { key: undefined, label: 'All' },
  { key: 'today', label: 'Today' },
  { key: 'this_week', label: 'This week' },
];
const CATEGORIES = ['coffee', 'food', 'study', 'sports', 'outdoors', 'games', 'music', 'arts', 'wellness'];

export default function DiscoverScreen() {
  const nav = useNavigation<any>();
  const { me } = useAuth();
  const [cards, setCards] = useState<FeedCard[]>([]);
  const [when, setWhen] = useState<string | undefined>(undefined);
  const [category, setCategory] = useState<string | undefined>(undefined);
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(async () => {
    try {
      setCards(await api.feed({ when, category }));
    } catch {
      setCards([]);
    }
  }, [when, category]);

  useFocusEffect(
    useCallback(() => {
      load();
    }, [load])
  );

  return (
    <View style={styles.screen}>
      <Backdrop />
      <SafeAreaView style={{ flex: 1 }} edges={['top']}>
        <FadeIn style={styles.header}>
          <Text style={styles.kicker}>NOW DEVELOPING</Text>
          <Text style={[type.title, { color: colors.ink }]}>What&apos;s happening</Text>
          <Text style={styles.campus}>{me?.campus.name}</Text>
        </FadeIn>

        <View>
          <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.filters}>
            {WHENS.map((w) => (
              <Pill key={w.label} label={w.label} active={when === w.key} onPress={() => setWhen(w.key)} />
            ))}
            <View style={styles.divider} />
            {CATEGORIES.map((c) => (
              <Pill
                key={c}
                label={`${categoryEmoji(c)} ${c}`}
                active={category === c}
                onPress={() => setCategory(category === c ? undefined : c)}
              />
            ))}
          </ScrollView>
        </View>

        <FlatList
          data={cards}
          keyExtractor={(c) => c.id}
          contentContainerStyle={{ padding: space.lg, paddingBottom: 120 }}
          refreshControl={
            <RefreshControl
              tintColor={colors.accent}
              refreshing={refreshing}
              onRefresh={async () => {
                setRefreshing(true);
                await load();
                setRefreshing(false);
              }}
            />
          }
          ListEmptyComponent={
            <Text style={styles.emptyText}>Nothing on the roll yet. Be the first to start something.</Text>
          }
          renderItem={({ item, index }) => (
            <FadeIn delay={Math.min(index, 8) * 55}>
              <Pressable
                style={({ pressed }) => [styles.card, pressed && { borderColor: colors.accent }]}
                onPress={() => nav.navigate('ActivityDetail', { id: item.id })}
              >
                <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'flex-start' }}>
                  <Text style={styles.emoji}>{categoryEmoji(item.category)}</Text>
                  <Text style={styles.stamp}>{whenLabel(item.ends_at).toUpperCase()}</Text>
                </View>
                <Text style={[type.heading, { color: colors.ink, marginTop: space.sm }]}>{item.title}</Text>
                <Text style={{ ...type.body, color: colors.inkSoft }}>{item.place_label}</Text>
                <View style={styles.cardMeta}>
                  <Text style={styles.going}>
                    {item.going_count}/{item.max_participants} going
                  </Text>
                  {item.status === 'full' && <Text style={styles.fullTag}>FULL</Text>}
                </View>
                {item.reasons.length > 0 && (
                  <View style={styles.reasons}>
                    {item.reasons.map((r) => (
                      <Pill key={r} label={r} tone="accent" />
                    ))}
                  </View>
                )}
              </Pressable>
            </FadeIn>
          )}
        />

        <Pressable style={({ pressed }) => [styles.fab, pressed && { transform: [{ scale: 0.94 }] }]} onPress={() => nav.navigate('Create')}>
          <View style={styles.fabRing} />
          <Text style={styles.fabPlus}>+</Text>
        </Pressable>
      </SafeAreaView>
    </View>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.bg },
  header: { paddingHorizontal: space.lg, paddingTop: space.sm, paddingBottom: space.md },
  kicker: { ...type.label, color: colors.accent, marginBottom: space.xs },
  campus: { fontFamily: fonts.mono, fontSize: 12, color: colors.inkFaint, marginTop: 2, letterSpacing: 0.5 },
  filters: { paddingHorizontal: space.lg, alignItems: 'center', paddingVertical: space.xs },
  divider: { width: 1, height: 24, backgroundColor: colors.line, marginRight: space.sm, marginBottom: space.sm },
  emptyText: { color: colors.inkFaint, textAlign: 'center', marginTop: space.xxl, fontFamily: fonts.sans },
  card: {
    backgroundColor: colors.surface,
    borderRadius: radius.lg,
    padding: space.lg,
    marginBottom: space.md,
    borderWidth: 1,
    borderColor: colors.line,
  },
  emoji: { fontSize: 28 },
  stamp: { ...type.stamp, marginTop: space.xs },
  cardMeta: { flexDirection: 'row', alignItems: 'center', gap: space.sm, marginTop: space.md },
  going: { fontFamily: fonts.mono, fontSize: 12, color: colors.inkSoft, letterSpacing: 0.5 },
  fullTag: {
    fontFamily: fonts.mono,
    fontSize: 11,
    letterSpacing: 1,
    color: colors.danger,
    backgroundColor: 'rgba(226,87,75,0.14)',
    paddingHorizontal: space.sm,
    paddingVertical: 2,
    borderRadius: radius.sm,
    overflow: 'hidden',
  },
  reasons: { flexDirection: 'row', flexWrap: 'wrap', marginTop: space.md },
  fab: {
    position: 'absolute',
    right: space.lg,
    bottom: space.xl,
    width: 64,
    height: 64,
    borderRadius: 32,
    backgroundColor: colors.accent,
    alignItems: 'center',
    justifyContent: 'center',
    shadowColor: colors.accent,
    shadowOpacity: 0.5,
    shadowRadius: 14,
    shadowOffset: { width: 0, height: 4 },
    elevation: 6,
  },
  fabRing: {
    position: 'absolute',
    width: 52,
    height: 52,
    borderRadius: 26,
    borderWidth: 2,
    borderColor: 'rgba(26,17,7,0.45)',
  },
  fabPlus: { color: colors.onAccent, fontSize: 30, marginTop: -2, fontFamily: fonts.sansBold },
});
