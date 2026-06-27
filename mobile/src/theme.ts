// "Darkroom / Analog Film" aesthetic.
// A warm near-black base lit by a safelight-amber accent, photo-paper ink, and a
// sharp Fuji-film teal for contrast. Typography pairs an editorial serif (Fraunces)
// with a humanist grotesque (Familjen Grotesk) and a 7-segment-ish mono used as the
// orange "date stamp" burned into disposable photos (Share Tech Mono).

export const colors = {
  bg: '#15110C', // warm darkroom black
  bgDeep: '#0E0B07', // for camera / fullscreen
  surface: '#1E1813', // lifted card
  surfaceHi: '#271E16', // hover / nested
  ink: '#F3E9D9', // photo-paper white
  inkSoft: '#B6A892',
  inkFaint: '#7C6F5D',
  line: '#2C241B', // warm hairline
  accent: '#F26B1F', // safelight / date-stamp orange
  accentSoft: '#3A2414', // deep amber for chip fills
  accent2: '#3FBFA6', // Fuji film teal (sharp accent)
  onAccent: '#1A1107', // dark ink for text on the orange
  success: '#5FB47C',
  danger: '#E2574B',
  locked: '#6E6354',
  flash: '#FFF6E9', // shutter flash
};

export const space = {
  xs: 4,
  sm: 8,
  md: 16,
  lg: 24,
  xl: 36,
  xxl: 56,
};

export const radius = {
  sm: 6,
  md: 12,
  lg: 18,
  pill: 999,
};

// Font family names as registered via useFonts in App.tsx.
export const fonts = {
  serif: 'Fraunces_700Bold',
  serifBlack: 'Fraunces_900Black',
  serifSemi: 'Fraunces_600SemiBold',
  serifItalic: 'Fraunces_500Medium_Italic',
  sans: 'FamiljenGrotesk_400Regular',
  sansMed: 'FamiljenGrotesk_500Medium',
  sansSemi: 'FamiljenGrotesk_600SemiBold',
  sansBold: 'FamiljenGrotesk_700Bold',
  mono: 'ShareTechMono_400Regular',
};

export const type = {
  display: { fontFamily: fonts.serifBlack, fontSize: 46, letterSpacing: -1 },
  title: { fontFamily: fonts.serif, fontSize: 30, letterSpacing: -0.5 },
  heading: { fontFamily: fonts.serifSemi, fontSize: 20 },
  body: { fontFamily: fonts.sans, fontSize: 16, lineHeight: 22 },
  bodyMed: { fontFamily: fonts.sansMed, fontSize: 16, lineHeight: 22 },
  label: { fontFamily: fonts.mono, fontSize: 12, letterSpacing: 1.5 },
  caption: { fontFamily: fonts.sans, fontSize: 12, lineHeight: 16 },
  stamp: { fontFamily: fonts.mono, fontSize: 12, letterSpacing: 1, color: colors.accent },
} as const;

// Layered atmosphere for backgrounds (consumed by expo-linear-gradient).
export const gradients = {
  // Vertical darkroom wash with a faint amber lift near the top.
  screen: ['#1B130B', '#15110C', '#100B07'] as const,
  // Safelight glow blob (orange → transparent).
  glow: ['rgba(242,107,31,0.20)', 'rgba(242,107,31,0)'] as const,
  // Bottom vignette to seat content.
  vignette: ['rgba(0,0,0,0)', 'rgba(0,0,0,0.45)'] as const,
  // Sepia film wash used while a photo "develops".
  develop: ['rgba(58,36,20,0.65)', 'rgba(21,17,12,0.2)'] as const,
};
