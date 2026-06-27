import { useNavigation } from '@react-navigation/native';
import React, { useState } from 'react';
import { Text, View } from 'react-native';

import { useAuth } from '../auth';
import { AppButton, Avatar, Field, Screen } from '../components';
import { colors, space, type } from '../theme';

export default function ProfileSetupScreen() {
  const nav = useNavigation<any>();
  const { me } = useAuth();
  const [name, setName] = useState('');

  return (
    <Screen>
      <View style={{ flex: 1, justifyContent: 'center' }}>
        <View style={{ alignItems: 'center', marginBottom: space.xl }}>
          <Avatar name={name || '?'} size={88} />
        </View>
        <Text style={[type.title, { color: colors.ink, marginBottom: space.xs }]}>
          What should people call you?
        </Text>
        <Text style={{ ...type.body, color: colors.inkSoft, marginBottom: space.lg }}>
          You're verified at {me?.campus.name}. Just a first name is great.
        </Text>
        <Field
          label="Display name"
          placeholder="Sam"
          value={name}
          onChangeText={setName}
          autoFocus
        />
        <AppButton
          label="Continue"
          onPress={() => nav.navigate('Interests', { name: name.trim() })}
          disabled={name.trim().length < 1}
        />
      </View>
    </Screen>
  );
}
