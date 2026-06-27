import { useRoute } from '@react-navigation/native';
import React, { useEffect, useState } from 'react';
import { ScrollView, Text, View } from 'react-native';

import { api, ApiError } from '../api';
import { useAuth } from '../auth';
import { AppButton, Pill, Screen } from '../components';
import { colors, space, type } from '../theme';

const MIN = 3;
const MAX = 5;

export default function InterestsScreen() {
  const route = useRoute<any>();
  const name: string = route.params?.name ?? '';
  const { refresh } = useAuth();
  const [catalog, setCatalog] = useState<{ id: number; label: string }[]>([]);
  const [selected, setSelected] = useState<number[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.interests().then(setCatalog).catch(() => {});
  }, []);

  const toggle = (id: number) => {
    setSelected((cur) =>
      cur.includes(id) ? cur.filter((x) => x !== id) : cur.length < MAX ? [...cur, id] : cur
    );
  };

  const finish = async () => {
    setError(null);
    setLoading(true);
    try {
      await api.patchMe({ display_name: name, interest_ids: selected });
      await refresh(); // flips the gate → main app
    } catch (e) {
      setError(e instanceof ApiError ? e.message : 'Something went wrong');
      setLoading(false);
    }
  };

  return (
    <Screen>
      <View style={{ flex: 1, paddingTop: space.xl }}>
        <Text style={[type.title, { color: colors.ink }]}>What are you into?</Text>
        <Text style={{ ...type.body, color: colors.inkSoft, marginBottom: space.lg }}>
          Pick {MIN}–{MAX}. We use these to surface things you'll like.
        </Text>
        <ScrollView contentContainerStyle={{ flexDirection: 'row', flexWrap: 'wrap' }}>
          {catalog.map((i) => (
            <Pill
              key={i.id}
              label={i.label}
              active={selected.includes(i.id)}
              onPress={() => toggle(i.id)}
            />
          ))}
        </ScrollView>
        {error && <Text style={{ color: colors.danger, marginBottom: space.sm }}>{error}</Text>}
        <AppButton
          label={selected.length < MIN ? `Pick ${MIN - selected.length} more` : 'Start exploring'}
          onPress={finish}
          loading={loading}
          disabled={selected.length < MIN}
        />
      </View>
    </Screen>
  );
}
