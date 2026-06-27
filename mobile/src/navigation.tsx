import { createBottomTabNavigator } from '@react-navigation/bottom-tabs';
import { createNativeStackNavigator } from '@react-navigation/native-stack';
import React from 'react';
import { ActivityIndicator, Text, View } from 'react-native';

import { useAuth } from './auth';
import ActivityDetailScreen from './screens/ActivityDetailScreen';
import CameraScreen from './screens/CameraScreen';
import CreateScreen from './screens/CreateScreen';
import DiscoverScreen from './screens/DiscoverScreen';
import InterestsScreen from './screens/InterestsScreen';
import MemoriesScreen from './screens/MemoriesScreen';
import ProfileScreen from './screens/ProfileScreen';
import ProfileSetupScreen from './screens/ProfileSetupScreen';
import ThreadScreen from './screens/ThreadScreen';
import VerifyEmailScreen from './screens/VerifyEmailScreen';
import { colors, fonts } from './theme';

const AuthStack = createNativeStackNavigator();
const AppStack = createNativeStackNavigator();
const Tabs = createBottomTabNavigator();

function tabIcon(emoji: string) {
  return ({ focused }: { focused: boolean }) => (
    <Text style={{ fontSize: 20, opacity: focused ? 1 : 0.4 }}>{emoji}</Text>
  );
}

function MainTabs() {
  return (
    <Tabs.Navigator
      screenOptions={{
        headerShown: false,
        tabBarActiveTintColor: colors.accent,
        tabBarInactiveTintColor: colors.inkFaint,
        tabBarStyle: {
          backgroundColor: colors.bgDeep,
          borderTopColor: colors.line,
          borderTopWidth: 1,
        },
        tabBarLabelStyle: { fontFamily: fonts.mono, fontSize: 10, letterSpacing: 1 },
      }}
    >
      <Tabs.Screen name="Discover" component={DiscoverScreen} options={{ tabBarIcon: tabIcon('🧭') }} />
      <Tabs.Screen name="Memories" component={MemoriesScreen} options={{ tabBarIcon: tabIcon('📷') }} />
      <Tabs.Screen name="Profile" component={ProfileScreen} options={{ tabBarIcon: tabIcon('🙂') }} />
    </Tabs.Navigator>
  );
}

function AuthFlow({ startAtProfile }: { startAtProfile: boolean }) {
  return (
    <AuthStack.Navigator
      initialRouteName={startAtProfile ? 'Profile' : 'Verify'}
      screenOptions={{ headerShown: false, contentStyle: { backgroundColor: colors.bg } }}
    >
      <AuthStack.Screen name="Verify" component={VerifyEmailScreen} />
      <AuthStack.Screen name="Profile" component={ProfileSetupScreen} />
      <AuthStack.Screen name="Interests" component={InterestsScreen} />
    </AuthStack.Navigator>
  );
}

function AppFlow() {
  return (
    <AppStack.Navigator
      screenOptions={{
        headerStyle: { backgroundColor: colors.bg },
        headerTintColor: colors.accent,
        headerTitleStyle: { fontFamily: fonts.serif, color: colors.ink },
        headerShadowVisible: false,
        contentStyle: { backgroundColor: colors.bg },
      }}
    >
      <AppStack.Screen name="Tabs" component={MainTabs} options={{ headerShown: false }} />
      <AppStack.Screen
        name="Create"
        component={CreateScreen}
        options={{ headerShown: false, presentation: 'modal' }}
      />
      <AppStack.Screen name="ActivityDetail" component={ActivityDetailScreen} options={{ title: '' }} />
      <AppStack.Screen
        name="Thread"
        component={ThreadScreen}
        options={({ route }: any) => ({ title: route.params?.title ?? 'Thread' })}
      />
      <AppStack.Screen
        name="Camera"
        component={CameraScreen}
        options={{ headerShown: false, presentation: 'fullScreenModal' }}
      />
    </AppStack.Navigator>
  );
}

export default function RootNavigator() {
  const { loading, token, me } = useAuth();
  if (loading) {
    return (
      <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center', backgroundColor: colors.bg }}>
        <ActivityIndicator color={colors.accent} />
      </View>
    );
  }
  const onboarded = !!token && !!me?.display_name;
  if (onboarded) return <AppFlow />;
  return <AuthFlow startAtProfile={!!token} />;
}
