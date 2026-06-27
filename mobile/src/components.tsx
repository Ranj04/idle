import { LinearGradient } from 'expo-linear-gradient';
import React, { useEffect, useState } from 'react';
import {
  ActivityIndicator,
  Animated,
  Easing,
  Pressable,
  StyleSheet,
  Text,
  TextInput,
  TextInputProps,
  View,
  ViewStyle,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { colors, fonts, gradients, radius, space, type } from './theme';

/** Full-bleed darkroom backdrop: vertical wash + a safelight glow in the top corner. */
export function Backdrop() {
  return (
    <View style={StyleSheet.absoluteFill} pointerEvents="none">
      <LinearGradient colors={gradients.screen} style={StyleSheet.absoluteFill} />
      <LinearGradient
        colors={gradients.glow}
        start={{ x: 0.85, y: 0 }}
        end={{ x: 0.2, y: 0.55 }}
        style={StyleSheet.absoluteFill}
      />
    </View>
  );
}

export function Screen({
  children,
  style,
}: {
  children: React.ReactNode;
  style?: ViewStyle;
}) {
  return (
    <View style={styles.screen}>
      <Backdrop />
      <SafeAreaView style={{ flex: 1 }} edges={['top', 'bottom']}>
        <View style={[styles.screenInner, style]}>{children}</View>
      </SafeAreaView>
    </View>
  );
}

/** Mount entrance: fade + rise. Pass `delay` to stagger siblings. */
export function FadeIn({
  children,
  delay = 0,
  offset = 10,
  style,
}: {
  children: React.ReactNode;
  delay?: number;
  offset?: number;
  style?: ViewStyle;
}) {
  const [t] = useState(() => new Animated.Value(0));
  useEffect(() => {
    Animated.timing(t, {
      toValue: 1,
      duration: 460,
      delay,
      easing: Easing.out(Easing.cubic),
      useNativeDriver: true,
    }).start();
  }, [t, delay]);
  return (
    <Animated.View
      style={[
        style,
        {
          opacity: t,
          transform: [
            { translateY: t.interpolate({ inputRange: [0, 1], outputRange: [offset, 0] }) },
          ],
        },
      ]}
    >
      {children}
    </Animated.View>
  );
}

/** Orange "date stamp" burned into the corner of a photo, like a disposable camera. */
export function DateStamp({ iso, style }: { iso: string; style?: ViewStyle }) {
  const d = new Date(iso);
  const yy = String(d.getFullYear()).slice(2);
  const mm = String(d.getMonth() + 1).padStart(2, '0');
  const dd = String(d.getDate()).padStart(2, '0');
  return (
    <View style={[stampStyles.wrap, style]}>
      <Text style={stampStyles.text}>{`${yy} ${mm} ${dd}`}</Text>
    </View>
  );
}

export function AppButton({
  label,
  onPress,
  variant = 'primary',
  disabled,
  loading,
}: {
  label: string;
  onPress: () => void;
  variant?: 'primary' | 'ghost' | 'danger';
  disabled?: boolean;
  loading?: boolean;
}) {
  const bg =
    variant === 'primary' ? colors.accent : variant === 'danger' ? colors.danger : 'transparent';
  const fg = variant === 'primary' ? colors.onAccent : variant === 'danger' ? '#fff' : colors.ink;
  return (
    <Pressable
      onPress={onPress}
      disabled={disabled || loading}
      style={({ pressed }) => [
        styles.button,
        { backgroundColor: bg, opacity: disabled ? 0.4 : pressed ? 0.88 : 1 },
        variant === 'ghost' && styles.buttonGhost,
        pressed && variant !== 'ghost' && { transform: [{ scale: 0.985 }] },
      ]}
    >
      {loading ? (
        <ActivityIndicator color={fg} />
      ) : (
        <Text style={[styles.buttonLabel, { color: fg }]}>{label}</Text>
      )}
    </Pressable>
  );
}

export function Pill({
  label,
  active,
  onPress,
  tone = 'neutral',
}: {
  label: string;
  active?: boolean;
  onPress?: () => void;
  tone?: 'neutral' | 'accent';
}) {
  const content = (
    <View
      style={[
        styles.pill,
        active && { backgroundColor: colors.accent, borderColor: colors.accent },
        tone === 'accent' && !active && { backgroundColor: colors.accentSoft, borderColor: colors.accentSoft },
      ]}
    >
      <Text
        style={[
          styles.pillLabel,
          active && { color: colors.onAccent },
          tone === 'accent' && !active && { color: colors.accent },
        ]}
      >
        {label}
      </Text>
    </View>
  );
  return onPress ? <Pressable onPress={onPress}>{content}</Pressable> : content;
}

export function Avatar({ name, size = 36 }: { name: string | null; size?: number }) {
  const initial = (name ?? '?').trim().charAt(0).toUpperCase() || '?';
  return (
    <View style={[styles.avatar, { width: size, height: size, borderRadius: size / 2 }]}>
      <Text style={{ color: colors.accent, fontFamily: fonts.serif, fontSize: size * 0.44 }}>
        {initial}
      </Text>
    </View>
  );
}

export function Faces({ people }: { people: { display_name: string | null }[] }) {
  const shown = people.slice(0, 5);
  return (
    <View style={{ flexDirection: 'row' }}>
      {shown.map((p, i) => (
        <View key={i} style={{ marginLeft: i === 0 ? 0 : -10 }}>
          <Avatar name={p.display_name} size={34} />
        </View>
      ))}
      {people.length > shown.length && (
        <View style={[styles.facesMore]}>
          <Text style={{ color: colors.inkSoft, fontFamily: fonts.mono, fontSize: 11 }}>
            +{people.length - shown.length}
          </Text>
        </View>
      )}
    </View>
  );
}

export function Field(props: TextInputProps & { label?: string }) {
  const { label, style, onFocus, onBlur, ...rest } = props;
  const [focused, setFocused] = useState(false);
  return (
    <View style={{ marginBottom: space.md }}>
      {label && <Text style={styles.fieldLabel}>{label}</Text>}
      <TextInput
        placeholderTextColor={colors.inkFaint}
        selectionColor={colors.accent}
        style={[styles.field, focused && { borderColor: colors.accent }, style]}
        onFocus={(e) => {
          setFocused(true);
          onFocus?.(e);
        }}
        onBlur={(e) => {
          setFocused(false);
          onBlur?.(e);
        }}
        {...rest}
      />
    </View>
  );
}

export function SectionLabel({ children }: { children: React.ReactNode }) {
  return (
    <View style={styles.sectionRow}>
      <View style={styles.sectionTick} />
      <Text style={styles.sectionLabel}>{children}</Text>
    </View>
  );
}

export function Empty({ text }: { text: string }) {
  return (
    <View style={styles.empty}>
      <Text style={styles.emptyMark}>○</Text>
      <Text style={{ color: colors.inkFaint, ...type.body, textAlign: 'center' }}>{text}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.bg },
  screenInner: { flex: 1, paddingHorizontal: space.lg },
  button: {
    height: 54,
    borderRadius: radius.sm,
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: space.lg,
  },
  buttonGhost: { borderWidth: 1, borderColor: colors.line, backgroundColor: 'transparent' },
  buttonLabel: { fontFamily: fonts.mono, fontSize: 14, letterSpacing: 1.5, textTransform: 'uppercase' },
  pill: {
    paddingHorizontal: space.md,
    paddingVertical: space.sm,
    borderRadius: radius.pill,
    borderWidth: 1,
    borderColor: colors.line,
    backgroundColor: colors.surface,
    marginRight: space.sm,
    marginBottom: space.sm,
  },
  pillLabel: { fontFamily: fonts.mono, fontSize: 12, letterSpacing: 0.5, color: colors.inkSoft },
  avatar: {
    backgroundColor: colors.accentSoft,
    alignItems: 'center',
    justifyContent: 'center',
    borderWidth: 2,
    borderColor: colors.bg,
  },
  facesMore: {
    width: 34,
    height: 34,
    borderRadius: 17,
    backgroundColor: colors.surfaceHi,
    alignItems: 'center',
    justifyContent: 'center',
    marginLeft: -10,
    borderWidth: 2,
    borderColor: colors.bg,
  },
  fieldLabel: { ...type.label, color: colors.inkSoft, marginBottom: space.sm, textTransform: 'uppercase' },
  field: {
    backgroundColor: colors.surface,
    borderWidth: 1,
    borderColor: colors.line,
    borderRadius: radius.md,
    paddingHorizontal: space.md,
    paddingVertical: space.md,
    ...type.body,
    color: colors.ink,
  },
  sectionRow: { flexDirection: 'row', alignItems: 'center', marginTop: space.lg, marginBottom: space.sm },
  sectionTick: { width: 14, height: 2, backgroundColor: colors.accent, marginRight: space.sm },
  sectionLabel: { ...type.label, color: colors.inkFaint, textTransform: 'uppercase' },
  empty: { flex: 1, alignItems: 'center', justifyContent: 'center', padding: space.xl, gap: space.md },
  emptyMark: { color: colors.line, fontSize: 44, fontFamily: fonts.mono },
});

const stampStyles = StyleSheet.create({
  wrap: {
    position: 'absolute',
    right: space.sm,
    bottom: space.sm,
    backgroundColor: 'rgba(0,0,0,0.35)',
    paddingHorizontal: 6,
    paddingVertical: 2,
    borderRadius: 3,
  },
  text: {
    fontFamily: fonts.mono,
    fontSize: 12,
    letterSpacing: 1,
    color: colors.accent,
    textShadowColor: 'rgba(242,107,31,0.6)',
    textShadowRadius: 6,
  },
});
