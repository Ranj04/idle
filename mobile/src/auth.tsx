import * as SecureStore from 'expo-secure-store';
import React, { createContext, useContext, useEffect, useState } from 'react';

import { api, Me, setAuthToken } from './api';
import { registerForPush } from './push';

const TOKEN_KEY = 'idle.token';

type AuthState = {
  loading: boolean;
  token: string | null;
  me: Me | null;
  signIn: (token: string) => Promise<void>;
  signOut: () => Promise<void>;
  refresh: () => Promise<void>;
};

const AuthContext = createContext<AuthState | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [loading, setLoading] = useState(true);
  const [token, setToken] = useState<string | null>(null);
  const [me, setMe] = useState<Me | null>(null);

  const signOut = async () => {
    // Stop this device getting the signed-out user's notifications. Best-effort:
    // the token may already be invalid (that's one reason we sign out).
    try {
      await api.clearPushToken();
    } catch {
      // ignore
    }
    await SecureStore.deleteItemAsync(TOKEN_KEY);
    setAuthToken(null);
    setToken(null);
    setMe(null);
  };

  const loadMe = async () => {
    try {
      setMe(await api.me());
      registerForPush(); // best-effort; no-op on the simulator
    } catch {
      // token invalid → sign out
      await signOut();
    }
  };

  useEffect(() => {
    (async () => {
      const stored = await SecureStore.getItemAsync(TOKEN_KEY);
      if (stored) {
        setAuthToken(stored);
        setToken(stored);
        await loadMe();
      }
      setLoading(false);
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const signIn = async (newToken: string) => {
    await SecureStore.setItemAsync(TOKEN_KEY, newToken);
    setAuthToken(newToken);
    setToken(newToken);
    setMe(await api.me());
  };

  const refresh = async () => {
    if (token) await loadMe();
  };

  return (
    <AuthContext.Provider value={{ loading, token, me, signIn, signOut, refresh }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within AuthProvider');
  return ctx;
}
