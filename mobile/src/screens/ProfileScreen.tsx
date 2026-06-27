import { useFocusEffect } from '@react-navigation/native';
import React, { useCallback, useState } from 'react';
import { Pressable, ScrollView, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { api } from '../api';
import { useAuth } from '../auth';
import { AppButton, Avatar, Backdrop, Pill, SectionLabel } from '../components';
import { colors, fonts, space, type } from '../theme';

export default function ProfileScreen() {
  const { me, signOut } = useAuth();
  const [blocked, setBlocked] = useState<{ user_id: string; display_name: string | null }[]>([]);

  const load = useCallback(async () => {
    try {
      setBlocked(await api.blocks());
    } catch {
      setBlocked([]);
    }
  }, []);

  useFocusEffect(useCallback(() => { load(); }, [load]));

  const unblock = async (userId: string) => {
    await api.unblock(userId);
    await load();
  };

  return (
    <SafeAreaView style={{ flex: 1, backgroundColor: colors.bg }} edges={['top']}>
      <Backdrop />
      <ScrollView contentContainerStyle={{ padding: space.lg }}>
        <View style={{ alignItems: 'center', marginVertical: space.lg }}>
          <Avatar name={me?.display_name ?? null} size={96} />
          <Text style={[type.title, { color: colors.ink, marginTop: space.md }]}>
            {me?.display_name}
          </Text>
          <Text style={{ ...type.body, color: colors.inkSoft }}>{me?.campus.name}</Text>
          <Text style={{ fontFamily: fonts.mono, fontSize: 12, color: colors.inkFaint, marginTop: 2 }}>
            {me?.edu_email}
          </Text>
        </View>

        <SectionLabel>Interests</SectionLabel>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', marginBottom: space.lg }}>
          {me?.interests.map((i) => <Pill key={i.id} label={i.label} tone="accent" />)}
          {me?.interests.length === 0 && (
            <Text style={{ color: colors.inkFaint }}>No interests yet.</Text>
          )}
        </View>

        <SectionLabel>Safety center</SectionLabel>
        <Text style={{ ...type.caption, color: colors.inkSoft, marginBottom: space.md }}>
          Block or report anyone from an activity. Blocked people can't see you, and you won't
          see them.
        </Text>
        {blocked.length === 0 ? (
          <Text style={{ color: colors.inkFaint, marginBottom: space.lg }}>You haven't blocked anyone.</Text>
        ) : (
          blocked.map((b) => (
            <View
              key={b.user_id}
              style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', marginBottom: space.sm }}
            >
              <Text style={{ ...type.body, color: colors.ink }}>{b.display_name ?? 'Someone'}</Text>
              <Pressable onPress={() => unblock(b.user_id)}>
                <Text style={{ color: colors.accent, fontWeight: '600' }}>Unblock</Text>
              </Pressable>
            </View>
          ))
        )}

        <View style={{ marginTop: space.xl }}>
          <AppButton label="Sign out" variant="ghost" onPress={signOut} />
        </View>
      </ScrollView>
    </SafeAreaView>
  );
}
