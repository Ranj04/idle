import { useFocusEffect, useNavigation, useRoute } from '@react-navigation/native';
import React, { useCallback, useState } from 'react';
import { Alert, Image, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';

import { ActivityDetail, api, ApiError, Photo } from '../api';
import { useAuth } from '../auth';
import { AppButton, Avatar, Backdrop, Faces, Pill, SectionLabel } from '../components';
import { categoryEmoji, whenLabel } from '../format';
import { colors, fonts, radius, space, type } from '../theme';

const GOING = ['approved', 'attended'];

export default function ActivityDetailScreen() {
  const route = useRoute<any>();
  const nav = useNavigation<any>();
  const { me } = useAuth();
  const id: string = route.params.id;
  const [detail, setDetail] = useState<ActivityDetail | null>(null);
  const [photos, setPhotos] = useState<Photo[]>([]);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const d = await api.getActivity(id);
      setDetail(d);
      if (d.viewer_state && GOING.includes(d.viewer_state)) {
        setPhotos(await api.photos(id));
      }
    } catch {
      // likely 404 (other campus / cancelled) → leave
      nav.goBack();
    }
  }, [id, nav]);

  useFocusEffect(useCallback(() => { load(); }, [load]));

  if (!detail) return <View style={{ flex: 1, backgroundColor: colors.bg }} />;

  const isCreator = me?.id === detail.creator.id;
  const isMember = detail.viewer_state != null && GOING.includes(detail.viewer_state);

  const act = async (fn: () => Promise<unknown>) => {
    setBusy(true);
    try {
      await fn();
      await load();
    } catch (e) {
      Alert.alert('Hmm', e instanceof ApiError ? e.message : 'Something went wrong');
    } finally {
      setBusy(false);
    }
  };

  const reportActivity = () => {
    Alert.alert('Report this activity', 'Why are you reporting it?', [
      { text: 'Cancel', style: 'cancel' },
      ...['spam', 'inappropriate', 'safety'].map((reason) => ({
        text: reason,
        onPress: () =>
          act(async () => {
            await api.report({ target_type: 'activity', target_id: id, reason });
            Alert.alert('Thanks', 'Our team will take a look.');
          }),
      })),
    ]);
  };

  const blockHost = () => {
    Alert.alert('Block host?', `You won't see ${detail.creator.display_name ?? 'their'} activities or messages.`, [
      { text: 'Cancel', style: 'cancel' },
      {
        text: 'Block',
        style: 'destructive',
        onPress: () => act(async () => {
          await api.block(detail.creator.id);
          nav.goBack();
        }),
      },
    ]);
  };

  return (
    <View style={{ flex: 1, backgroundColor: colors.bg }}>
      <Backdrop />
      <ScrollView style={{ flex: 1 }} contentContainerStyle={{ padding: space.lg }}>
      <Text style={{ fontSize: 44 }}>{categoryEmoji(detail.category)}</Text>
      <Text style={[type.title, { color: colors.ink, marginTop: space.sm }]}>{detail.title}</Text>
      <Text style={{ ...type.body, color: colors.inkSoft }}>{detail.place_label}</Text>
      <View style={{ flexDirection: 'row', gap: space.sm, marginTop: space.sm }}>
        <Pill label={`ends ${whenLabel(detail.ends_at)}`} tone="accent" />
        <Pill label={`${detail.going_count}/${detail.max_participants} going`} />
        {detail.status !== 'open' && <Pill label={detail.status} />}
      </View>

      {detail.description ? (
        <Text style={{ ...type.body, color: colors.ink, marginTop: space.md }}>{detail.description}</Text>
      ) : null}

      <View style={{ flexDirection: 'row', alignItems: 'center', marginTop: space.lg }}>
        <Avatar name={detail.creator.display_name} size={36} />
        <Text style={{ ...type.body, color: colors.inkSoft, marginLeft: space.sm }}>
          Hosted by {detail.creator.display_name ?? 'someone'}
        </Text>
      </View>

      <SectionLabel>Who's going</SectionLabel>
      <Faces people={detail.participants} />

      {/* Primary CTA */}
      <View style={{ marginTop: space.lg, gap: space.sm }}>
        {!detail.viewer_state && detail.status !== 'full' && (
          <AppButton label="Request to join" onPress={() => act(() => api.requestJoin(id))} loading={busy} />
        )}
        {detail.viewer_state === 'requested' && (
          <>
            <AppButton label="Request sent ✓" onPress={() => {}} variant="ghost" disabled />
            <AppButton label="Cancel request" onPress={() => act(() => api.leave(id))} variant="ghost" />
          </>
        )}
        {detail.viewer_state === 'declined' && (
          <Text style={{ color: colors.inkSoft }}>Your request wasn't accepted.</Text>
        )}
        {isMember && (
          <>
            <AppButton label="Open group thread" onPress={() => nav.navigate('Thread', { id, title: detail.title })} />
            <AppButton
              label="📷 Camera"
              variant="ghost"
              onPress={() => nav.navigate('Camera', { id, endsAt: detail.ends_at })}
            />
          </>
        )}
      </View>

      {/* Host: pending requests */}
      {isCreator && detail.pending.length > 0 && (
        <>
          <SectionLabel>Requests to join</SectionLabel>
          {detail.pending.map((p) => (
            <View key={p.user_id} style={styles.pendingRow}>
              <View style={{ flexDirection: 'row', alignItems: 'center', flex: 1 }}>
                <Avatar name={p.display_name} size={32} />
                <Text style={{ ...type.body, color: colors.ink, marginLeft: space.sm }}>
                  {p.display_name ?? 'Someone'}
                </Text>
              </View>
              <Pressable onPress={() => act(() => api.approve(id, p.user_id))} style={styles.approve}>
                <Text style={{ color: '#fff', fontFamily: fonts.sansSemi }}>Approve</Text>
              </Pressable>
              <Pressable onPress={() => act(() => api.decline(id, p.user_id))} style={styles.decline}>
                <Text style={{ color: colors.inkSoft, fontFamily: fonts.sans }}>Decline</Text>
              </Pressable>
            </View>
          ))}
        </>
      )}

      {/* Photo album: locked placeholders + revealed shots */}
      {isMember && photos.length > 0 && (
        <>
          <SectionLabel>Memories</SectionLabel>
          <ScrollView horizontal showsHorizontalScrollIndicator={false}>
            {photos.map((p) =>
              p.locked || !p.url ? (
                <View key={p.id} style={styles.lockedTile}>
                  <Text style={{ fontSize: 22 }}>🔒</Text>
                  <Text style={{ ...type.caption, color: colors.locked, textAlign: 'center' }}>
                    unlocks {whenLabel(p.unlocks_at)}
                  </Text>
                </View>
              ) : (
                <Image key={p.id} source={{ uri: p.url }} style={styles.tile} />
              )
            )}
          </ScrollView>
        </>
      )}

      {/* Safety + leave */}
      <View style={{ marginTop: space.xl, gap: space.sm }}>
        {isMember && !isCreator && (
          <AppButton label="Leave activity" variant="ghost" onPress={() => act(() => api.leave(id))} />
        )}
        {isCreator && detail.status !== 'cancelled' && (
          <AppButton
            label="Cancel activity"
            variant="danger"
            onPress={() =>
              Alert.alert('Cancel this activity?', 'This removes it for everyone.', [
                { text: 'Keep it', style: 'cancel' },
                {
                  text: 'Cancel it',
                  style: 'destructive',
                  onPress: () => act(async () => {
                    await api.patchActivity(id, { cancel: true });
                    nav.goBack();
                  }),
                },
              ])
            }
          />
        )}
        {!isCreator && (
          <View style={{ flexDirection: 'row', justifyContent: 'center', gap: space.lg, marginTop: space.sm }}>
            <Pressable onPress={reportActivity}>
              <Text style={{ color: colors.inkFaint }}>Report</Text>
            </Pressable>
            <Pressable onPress={blockHost}>
              <Text style={{ color: colors.inkFaint }}>Block host</Text>
            </Pressable>
          </View>
        )}
      </View>
      <View style={{ height: space.xxl }} />
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  pendingRow: { flexDirection: 'row', alignItems: 'center', marginBottom: space.sm },
  approve: {
    backgroundColor: colors.success,
    paddingHorizontal: space.md,
    paddingVertical: space.sm,
    borderRadius: radius.sm,
    marginRight: space.sm,
  },
  decline: { paddingHorizontal: space.sm, paddingVertical: space.sm },
  tile: { width: 110, height: 110, borderRadius: radius.md, marginRight: space.sm, backgroundColor: colors.line },
  lockedTile: {
    width: 110,
    height: 110,
    borderRadius: radius.md,
    marginRight: space.sm,
    backgroundColor: colors.surface,
    borderWidth: 1,
    borderColor: colors.line,
    alignItems: 'center',
    justifyContent: 'center',
    gap: space.xs,
  },
});
