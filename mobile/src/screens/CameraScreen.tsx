import { useNavigation, useRoute } from '@react-navigation/native';
import * as ImagePicker from 'expo-image-picker';
import { StatusBar } from 'expo-status-bar';
import React, { useState } from 'react';
import { Alert, Animated, Image, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { api, ApiError } from '../api';
import { DateStamp } from '../components';
import { whenLabel } from '../format';
import { colors, fonts, radius, space } from '../theme';

const SHOTS = 5;

export default function CameraScreen() {
  const route = useRoute<any>();
  const nav = useNavigation<any>();
  const insets = useSafeAreaInsets();
  const id: string = route.params.id;
  const endsAt: string = route.params.endsAt;
  const [taken, setTaken] = useState<{ uri: string; at: string }[]>([]);
  const [busy, setBusy] = useState(false);
  const remaining = SHOTS - taken.length;
  const [flash] = useState(() => new Animated.Value(0));

  const triggerFlash = () => {
    flash.setValue(0);
    Animated.sequence([
      Animated.timing(flash, { toValue: 1, duration: 70, useNativeDriver: true }),
      Animated.timing(flash, { toValue: 0, duration: 320, useNativeDriver: true }),
    ]).start();
  };

  const capture = async () => {
    if (remaining <= 0 || busy) return;
    // Camera in prod; library in the simulator (no camera hardware).
    let result;
    try {
      const perm = await ImagePicker.requestCameraPermissionsAsync();
      if (perm.granted) {
        result = await ImagePicker.launchCameraAsync({ mediaTypes: ['images'], quality: 0.7 });
      }
    } catch {
      result = undefined;
    }
    if (!result || result.canceled) {
      const libPerm = await ImagePicker.requestMediaLibraryPermissionsAsync();
      if (!libPerm.granted) return;
      result = await ImagePicker.launchImageLibraryAsync({ mediaTypes: ['images'], quality: 0.7 });
    }
    if (result.canceled || !result.assets?.[0]) return;

    setBusy(true);
    triggerFlash();
    try {
      const asset = result.assets[0];
      await api.uploadPhoto(id, asset.uri, asset.mimeType ?? 'image/jpeg');
      setTaken((t) => [...t, { uri: result.assets![0].uri, at: new Date().toISOString() }]);
    } catch (e) {
      Alert.alert('Upload failed', e instanceof ApiError ? e.message : 'Try again');
    } finally {
      setBusy(false);
    }
  };

  return (
    <View
      style={[
        styles.root,
        { paddingTop: Math.max(insets.top, 44), paddingBottom: Math.max(insets.bottom, 12) },
      ]}
    >
      <StatusBar style="light" />
      <View style={styles.header}>
        <Pressable onPress={() => nav.goBack()} hitSlop={16} style={styles.doneHit}>
          <Text style={styles.done}>DONE</Text>
        </Pressable>
        <View style={styles.counter}>
          <View style={styles.recDot} />
          <Text style={styles.counterText}>{remaining} LEFT</Text>
        </View>
      </View>

      <View style={styles.viewfinder}>
        <View style={styles.frame}>
          <View style={[styles.corner, styles.tl]} />
          <View style={[styles.corner, styles.tr]} />
          <View style={[styles.corner, styles.bl]} />
          <View style={[styles.corner, styles.br]} />
          <Text style={{ fontSize: 56 }}>📷</Text>
          <Text style={styles.vfTitle}>Disposable camera</Text>
        </View>
        <Text style={styles.vfHint}>
          Your shots stay sealed until the activity wraps up — they unlock {whenLabel(endsAt)}.
        </Text>
      </View>

      {taken.length > 0 && (
        <ScrollView horizontal style={{ maxHeight: 104 }} contentContainerStyle={styles.rollStrip}>
          {taken.map((shot, i) => (
            <View key={i} style={styles.sealed}>
              <Image source={{ uri: shot.uri }} style={styles.sealedImg} blurRadius={20} />
              <Text style={{ position: 'absolute', fontSize: 18 }}>🔒</Text>
              <DateStamp iso={shot.at} style={{ right: 4, bottom: 4 }} />
            </View>
          ))}
        </ScrollView>
      )}

      <View style={styles.controls}>
        <Pressable
          onPress={capture}
          disabled={remaining <= 0 || busy}
          style={({ pressed }) => [
            styles.shutter,
            (remaining <= 0 || busy) && { opacity: 0.4 },
            pressed && { transform: [{ scale: 0.92 }] },
          ]}
        >
          <View style={styles.shutterInner} />
        </Pressable>
        <Text style={styles.controlHint}>{remaining > 0 ? 'TAP TO CAPTURE' : 'ROLL FINISHED'}</Text>
      </View>

      <Animated.View pointerEvents="none" style={[styles.flash, { opacity: flash }]} />
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.bgDeep },
  header: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingHorizontal: space.lg,
    paddingVertical: space.sm,
  },
  doneHit: { paddingVertical: space.xs, paddingRight: space.md },
  done: { color: colors.ink, fontFamily: fonts.mono, fontSize: 13, letterSpacing: 1.5 },
  counter: { flexDirection: 'row', alignItems: 'center', gap: space.sm },
  recDot: { width: 8, height: 8, borderRadius: 4, backgroundColor: colors.accent },
  counterText: { color: colors.accent, fontFamily: fonts.mono, fontSize: 13, letterSpacing: 1.5 },
  viewfinder: { flex: 1, alignItems: 'center', justifyContent: 'center', paddingHorizontal: space.xl },
  frame: {
    width: 240,
    height: 240,
    alignItems: 'center',
    justifyContent: 'center',
    gap: space.md,
  },
  corner: { position: 'absolute', width: 26, height: 26, borderColor: colors.accent },
  tl: { top: 0, left: 0, borderTopWidth: 2, borderLeftWidth: 2 },
  tr: { top: 0, right: 0, borderTopWidth: 2, borderRightWidth: 2 },
  bl: { bottom: 0, left: 0, borderBottomWidth: 2, borderLeftWidth: 2 },
  br: { bottom: 0, right: 0, borderBottomWidth: 2, borderRightWidth: 2 },
  vfTitle: { color: colors.ink, fontFamily: fonts.serif, fontSize: 20 },
  vfHint: {
    color: colors.inkSoft,
    textAlign: 'center',
    marginTop: space.lg,
    fontFamily: fonts.sans,
    fontSize: 14,
    lineHeight: 20,
  },
  rollStrip: { padding: space.md, gap: space.sm },
  sealed: { width: 76, height: 76, borderRadius: radius.sm, overflow: 'hidden', alignItems: 'center', justifyContent: 'center', borderWidth: 1, borderColor: colors.line },
  sealedImg: { position: 'absolute', top: 0, left: 0, width: 76, height: 76 },
  controls: { alignItems: 'center', paddingBottom: space.xl, paddingTop: space.md },
  shutter: {
    width: 80,
    height: 80,
    borderRadius: 40,
    borderWidth: 4,
    borderColor: colors.accent,
    alignItems: 'center',
    justifyContent: 'center',
  },
  shutterInner: { width: 62, height: 62, borderRadius: 31, backgroundColor: colors.accent },
  controlHint: { color: colors.inkFaint, marginTop: space.md, fontFamily: fonts.mono, fontSize: 12, letterSpacing: 1.5 },
  flash: { position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, backgroundColor: colors.flash },
});
