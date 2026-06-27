import * as Device from 'expo-device';
import * as Notifications from 'expo-notifications';

import { api } from './api';

// Show banners for foreground notifications.
Notifications.setNotificationHandler({
  handleNotification: async () => ({
    shouldShowBanner: true,
    shouldShowList: true,
    shouldPlaySound: false,
    shouldSetBadge: false,
  }),
});

/**
 * Register this device's Expo push token with the backend. No-op on the
 * simulator (APNs/push requires a physical device). Best-effort: never throws.
 */
export async function registerForPush(): Promise<void> {
  try {
    if (!Device.isDevice) return;
    let status = (await Notifications.getPermissionsAsync()).status;
    if (status !== 'granted') {
      status = (await Notifications.requestPermissionsAsync()).status;
    }
    if (status !== 'granted') return;
    const token = (await Notifications.getExpoPushTokenAsync()).data;
    await api.registerPushToken(token);
  } catch {
    // best-effort; never block the app on push setup
  }
}
