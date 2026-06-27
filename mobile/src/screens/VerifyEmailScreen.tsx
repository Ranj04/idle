import { useNavigation } from '@react-navigation/native';
import React, { useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { api, ApiError } from '../api';
import { useAuth } from '../auth';
import { AppButton, FadeIn, Field, Screen } from '../components';
import { colors, fonts, space, type } from '../theme';

export default function VerifyEmailScreen() {
  const nav = useNavigation<any>();
  const { signIn } = useAuth();
  const [stage, setStage] = useState<'email' | 'code'>('email');
  const [email, setEmail] = useState('');
  const [code, setCode] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const sendCode = async () => {
    setError(null);
    setLoading(true);
    try {
      await api.requestOtp(email.trim());
      setStage('code');
    } catch (e) {
      setError(e instanceof ApiError ? e.message : 'Something went wrong');
    } finally {
      setLoading(false);
    }
  };

  const verify = async () => {
    setError(null);
    setLoading(true);
    try {
      const { access_token } = await api.verifyOtp(email.trim(), code.trim());
      await signIn(access_token);
      nav.navigate('Profile');
    } catch (e) {
      setError(e instanceof ApiError ? e.message : 'Something went wrong');
    } finally {
      setLoading(false);
    }
  };

  return (
    <Screen>
      <View style={{ flex: 1, justifyContent: 'center' }}>
        <FadeIn>
          <Text style={styles.kicker}>CAMPUS · DEVELOPED AFTER DARK</Text>
          <Text style={[type.display, { color: colors.ink }]}>idle</Text>
          <Text style={styles.tagline}>something to do, someone to do it with</Text>
        </FadeIn>

        <FadeIn delay={140}>
          {stage === 'email' ? (
            <>
              <Field
                label="Your .edu email"
                placeholder="you@sfsu.edu"
                autoCapitalize="none"
                keyboardType="email-address"
                value={email}
                onChangeText={setEmail}
              />
              <AppButton label="Send code" onPress={sendCode} loading={loading} disabled={!email.includes('@')} />
            </>
          ) : (
            <>
              <Field
                label="6-digit code"
                placeholder="123456"
                keyboardType="number-pad"
                maxLength={6}
                value={code}
                onChangeText={setCode}
              />
              <AppButton label="Verify" onPress={verify} loading={loading} disabled={code.length !== 6} />
              <Text style={{ ...type.caption, color: colors.inkFaint, marginTop: space.md }}>
                Dev: the code is printed in the API server console.
              </Text>
            </>
          )}

          {error && <Text style={{ color: colors.danger, marginTop: space.md, fontFamily: fonts.sans }}>{error}</Text>}
        </FadeIn>
      </View>
    </Screen>
  );
}

const styles = StyleSheet.create({
  kicker: { ...type.label, color: colors.accent, marginBottom: space.sm },
  tagline: {
    fontFamily: fonts.serifItalic,
    fontSize: 18,
    color: colors.inkSoft,
    marginTop: space.xs,
    marginBottom: space.xl,
  },
});
