import { useFocusEffect } from '@react-navigation/native';
import { LinearGradient } from 'expo-linear-gradient';
import React, { useCallback, useState } from 'react';
import { Alert, Animated, Easing, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { api, Memory } from '../api';
import { Backdrop, DateStamp, Empty, FadeIn } from '../components';
import { colors, fonts, gradients, radius, space, type } from '../theme';

/** A photo that "develops" — a sepia wash fades away and the image resolves into focus. */
function DevelopingImage({ uri }: { uri: string }) {
  const [dev] = useState(() => new Animated.Value(1));
  const develop = () =>
    Animated.timing(dev, {
      toValue: 0,
      duration: 1200,
      easing: Easing.out(Easing.cubic),
      useNativeDriver: true,
    }).start();
  return (
    <View style={StyleSheet.absoluteFill}>
      <Animated.Image
        source={{ uri }}
        onLoadEnd={develop}
        style={[styles.img, { opacity: dev.interpolate({ inputRange: [0, 1], outputRange: [1, 0.25] }) }]}
      />
      <Animated.View style={[StyleSheet.absoluteFill, { opacity: dev }]} pointerEvents="none">
        <LinearGradient colors={gradients.develop} style={StyleSheet.absoluteFill} />
      </Animated.View>
    </View>
  );
}

export default function MemoriesScreen() {
  const [memories, setMemories] = useState<Memory[]>([]);

  const load = useCallback(async () => {
    try {
      setMemories(await api.memories());
    } catch {
      setMemories([]);
    }
  }, []);

  useFocusEffect(useCallback(() => { load(); }, [load]));

  const share = (m: Memory) => {
    Alert.alert('Share this memory', `Currently: ${m.visibility}`, [
      { text: 'Keep private', onPress: () => act(m.id, 'private') },
      { text: 'Share to profile', onPress: () => act(m.id, 'profile') },
      { text: 'Share to campus', onPress: () => act(m.id, 'campus') },
      { text: 'Cancel', style: 'cancel' },
    ]);
  };

  const act = async (photoId: string, visibility: string) => {
    try {
      await api.patchPhoto(photoId, visibility);
      await load();
    } catch (e: any) {
      Alert.alert('Hmm', e?.message ?? 'Try again');
    }
  };

  return (
    <View style={{ flex: 1, backgroundColor: colors.bg }}>
      <Backdrop />
      <SafeAreaView style={{ flex: 1 }} edges={['top']}>
        <FadeIn style={{ padding: space.lg }}>
          <Text style={styles.kicker}>THE ROLL</Text>
          <Text style={[type.title, { color: colors.ink }]}>Memories</Text>
          <Text style={styles.sub}>Disposable shots, revealed after each activity.</Text>
        </FadeIn>
        {memories.length === 0 ? (
          <Empty text="Your sealed shots appear here once your activities wrap up." />
        ) : (
          <ScrollView contentContainerStyle={styles.grid}>
            {memories.map((m, i) => (
              <FadeIn key={m.id} delay={Math.min(i, 10) * 60} style={styles.cellWrap}>
                <Pressable style={styles.cell} onPress={() => share(m)}>
                  <DevelopingImage uri={m.url} />
                  <DateStamp iso={m.captured_at} />
                  <View style={styles.caption}>
                    <Text numberOfLines={1} style={styles.capTitle}>
                      {m.activity_title}
                    </Text>
                    <Text style={styles.capMeta}>{m.visibility.toUpperCase()}</Text>
                  </View>
                </Pressable>
              </FadeIn>
            ))}
          </ScrollView>
        )}
      </SafeAreaView>
    </View>
  );
}

const styles = StyleSheet.create({
  kicker: { ...type.label, color: colors.accent, marginBottom: space.xs },
  sub: { ...type.caption, color: colors.inkFaint, marginTop: space.xs, fontFamily: fonts.serifItalic, fontSize: 14 },
  grid: { flexDirection: 'row', flexWrap: 'wrap', paddingHorizontal: space.md, paddingBottom: space.xxl },
  cellWrap: { width: '50%', padding: '2%' },
  cell: {
    aspectRatio: 0.82,
    borderRadius: radius.sm,
    overflow: 'hidden',
    backgroundColor: colors.bgDeep,
    borderWidth: 1,
    borderColor: colors.line,
  },
  img: { position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, width: '100%', height: '100%' },
  caption: { position: 'absolute', bottom: 0, left: 0, right: 0, padding: space.sm, backgroundColor: 'rgba(14,11,7,0.55)' },
  capTitle: { color: colors.ink, fontFamily: fonts.sansMed, fontSize: 13 },
  capMeta: { color: colors.accent, fontFamily: fonts.mono, fontSize: 10, letterSpacing: 1, marginTop: 1 },
});
