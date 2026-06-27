import { useNavigation } from '@react-navigation/native';
import React, { useState } from 'react';
import { Pressable, ScrollView, Text, View } from 'react-native';

import { api, ApiError } from '../api';
import { AppButton, Backdrop, Field, Pill, SectionLabel } from '../components';
import { categoryEmoji } from '../format';
import { colors, fonts, space, type } from '../theme';

const CATEGORIES = ['coffee', 'food', 'study', 'sports', 'outdoors', 'games', 'music', 'arts', 'wellness'];

function endsAtFor(preset: string): string {
  const d = new Date();
  if (preset === '2h') d.setHours(d.getHours() + 2);
  else if (preset === 'tonight') {
    d.setHours(21, 0, 0, 0);
    if (d.getTime() < Date.now()) d.setDate(d.getDate() + 1);
  } else {
    d.setDate(d.getDate() + 1);
    d.setHours(18, 0, 0, 0);
  }
  return d.toISOString();
}

export default function CreateScreen() {
  const nav = useNavigation<any>();
  const [title, setTitle] = useState('');
  const [category, setCategory] = useState('coffee');
  const [place, setPlace] = useState('');
  const [when, setWhen] = useState('this_week');
  const [endPreset, setEndPreset] = useState('2h');
  const [cap, setCap] = useState(5);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const create = async () => {
    setError(null);
    setLoading(true);
    try {
      const act = await api.createActivity({
        title: title.trim(),
        category,
        place_label: place.trim(),
        window_type: when,
        ends_at: endsAtFor(endPreset),
        max_participants: cap,
      });
      nav.replace('ActivityDetail', { id: act.id });
    } catch (e) {
      setError(e instanceof ApiError ? e.message : 'Something went wrong');
      setLoading(false);
    }
  };

  const ready = title.trim().length > 0 && place.trim().length > 0;

  return (
    <View style={{ flex: 1, backgroundColor: colors.bg }}>
      <Backdrop />
      <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', padding: space.lg }}>
        <Pressable onPress={() => nav.goBack()}>
          <Text style={{ fontFamily: fonts.mono, fontSize: 13, letterSpacing: 1, color: colors.inkSoft }}>CANCEL</Text>
        </Pressable>
        <Text style={[type.heading, { color: colors.ink }]}>Start something</Text>
        <View style={{ width: 50 }} />
      </View>

      <ScrollView contentContainerStyle={{ padding: space.lg, paddingTop: 0 }}>
        <Field label="What is it?" placeholder="Morning coffee" value={title} onChangeText={setTitle} autoFocus />

        <SectionLabel>Category</SectionLabel>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', marginBottom: space.md }}>
          {CATEGORIES.map((c) => (
            <Pill key={c} label={`${categoryEmoji(c)} ${c}`} active={category === c} onPress={() => setCategory(c)} />
          ))}
        </View>

        <Field label="Where?" placeholder="Quad cafe" value={place} onChangeText={setPlace} />

        <SectionLabel>When</SectionLabel>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', marginBottom: space.md }}>
          {['today', 'this_week', 'scheduled'].map((w) => (
            <Pill key={w} label={w.replace('_', ' ')} active={when === w} onPress={() => setWhen(w)} />
          ))}
        </View>

        <SectionLabel>Wraps up</SectionLabel>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', marginBottom: space.md }}>
          {[
            { k: '2h', l: 'in 2 hours' },
            { k: 'tonight', l: 'tonight' },
            { k: 'tomorrow', l: 'tomorrow' },
          ].map((p) => (
            <Pill key={p.k} label={p.l} active={endPreset === p.k} onPress={() => setEndPreset(p.k)} />
          ))}
        </View>

        <SectionLabel>Spots (including you)</SectionLabel>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: space.lg, marginBottom: space.lg }}>
          <Pressable onPress={() => setCap((c) => Math.max(2, c - 1))}>
            <Text style={{ fontSize: 30, color: colors.inkSoft }}>−</Text>
          </Pressable>
          <Text style={[type.title, { color: colors.ink }]}>{cap}</Text>
          <Pressable onPress={() => setCap((c) => Math.min(50, c + 1))}>
            <Text style={{ fontSize: 30, color: colors.inkSoft }}>+</Text>
          </Pressable>
        </View>

        {error && <Text style={{ color: colors.danger, marginBottom: space.sm }}>{error}</Text>}
        <AppButton label="Post it" onPress={create} loading={loading} disabled={!ready} />
      </ScrollView>
    </View>
  );
}
