import * as FileSystem from 'expo-file-system/legacy';

// API client for the idle backend. Set EXPO_PUBLIC_API_URL (e.g. in mobile/.env.local)
// to reach the API from a physical device or the Android emulator. The localhost
// fallback only works in the iOS simulator, where localhost reaches the host.
export const DEFAULT_API_BASE = 'http://localhost:8000';

export function resolveApiBase(configured: string | undefined): string {
  const value = configured?.trim();
  return (value || DEFAULT_API_BASE).replace(/\/+$/, '');
}

export const API_BASE = resolveApiBase(process.env.EXPO_PUBLIC_API_URL);

let authToken: string | null = null;
export function setAuthToken(token: string | null) {
  authToken = token;
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

type Opts = { method?: string; json?: unknown; body?: any; headers?: Record<string, string> };

async function request<T>(path: string, opts: Opts = {}): Promise<T> {
  const headers: Record<string, string> = { ...(opts.headers ?? {}) };
  if (authToken) headers.Authorization = `Bearer ${authToken}`;
  let body = opts.body;
  if (opts.json !== undefined) {
    headers['Content-Type'] = 'application/json';
    body = JSON.stringify(opts.json);
  }
  const res = await fetch(API_BASE + path, { method: opts.method ?? 'GET', headers, body });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      detail = (await res.json()).detail ?? detail;
    } catch {
      // ignore
    }
    throw new ApiError(res.status, detail);
  }
  if (res.status === 204) return null as T;
  return res.json() as Promise<T>;
}

export type Me = {
  id: string;
  edu_email: string;
  display_name: string | null;
  photo_url: string | null;
  bio: string | null;
  campus: { id: string; name: string };
  interests: { id: number; label: string }[];
};

export type FeedCard = {
  id: string;
  title: string;
  category: string;
  place_label: string;
  starts_at: string | null;
  ends_at: string;
  window_type: string;
  status: string;
  going_count: number;
  max_participants: number;
  spots_left: number;
  creator_display_name: string | null;
  reasons: string[];
  score: number;
};

export type Participant = {
  user_id: string;
  display_name: string | null;
  photo_url: string | null;
  state: string;
};

export type ActivityDetail = {
  id: string;
  title: string;
  category: string;
  description: string | null;
  place_label: string;
  starts_at: string | null;
  ends_at: string;
  window_type: string;
  max_participants: number;
  visibility: string;
  status: string;
  going_count: number;
  spots_left: number;
  creator: { id: string; display_name: string | null; photo_url: string | null };
  created_at: string;
  participants: Participant[];
  pending: Participant[];
  viewer_state: string | null;
};

export type Message = {
  id: string;
  activity_id: string;
  user_id: string;
  author_display_name: string | null;
  body: string;
  created_at: string;
};

export type Photo = {
  id: string;
  activity_id: string;
  user_id: string;
  captured_at: string;
  unlocks_at: string;
  visibility: string;
  locked: boolean;
  url: string | null;
};

export type Memory = {
  id: string;
  activity_id: string;
  activity_title: string;
  captured_at: string;
  unlocks_at: string;
  visibility: string;
  url: string;
};

export const api = {
  requestOtp: (edu_email: string) =>
    request<{ detail: string }>('/auth/request-otp', { method: 'POST', json: { edu_email } }),
  verifyOtp: (edu_email: string, code: string) =>
    request<{ access_token: string }>('/auth/verify-otp', {
      method: 'POST',
      json: { edu_email, code },
    }),
  me: () => request<Me>('/me'),
  patchMe: (patch: Partial<{ display_name: string; bio: string; interest_ids: number[] }>) =>
    request<Me>('/me', { method: 'PATCH', json: patch }),
  registerPushToken: (token: string) =>
    request<{ detail: string }>('/me/push-token', { method: 'POST', json: { token } }),
  clearPushToken: () => request<null>('/me/push-token', { method: 'DELETE' }),
  interests: () => request<{ id: number; label: string }[]>('/interests'),

  feed: (params: { when?: string; category?: string } = {}) => {
    const q = new URLSearchParams();
    if (params.when) q.set('when', params.when);
    if (params.category) q.set('category', params.category);
    const qs = q.toString();
    return request<FeedCard[]>(`/activities${qs ? `?${qs}` : ''}`);
  },
  createActivity: (body: Record<string, unknown>) =>
    request<ActivityDetail>('/activities', { method: 'POST', json: body }),
  patchActivity: (id: string, body: Record<string, unknown>) =>
    request<ActivityDetail>(`/activities/${id}`, { method: 'PATCH', json: body }),
  getActivity: (id: string) => request<ActivityDetail>(`/activities/${id}`),
  requestJoin: (id: string) =>
    request<ActivityDetail>(`/activities/${id}/requests`, { method: 'POST' }),
  approve: (id: string, userId: string) =>
    request<ActivityDetail>(`/activities/${id}/requests/${userId}/approve`, { method: 'POST' }),
  decline: (id: string, userId: string) =>
    request<ActivityDetail>(`/activities/${id}/requests/${userId}/decline`, { method: 'POST' }),
  leave: (id: string) => request<ActivityDetail>(`/activities/${id}/leave`, { method: 'POST' }),

  messages: (id: string) => request<Message[]>(`/activities/${id}/messages`),
  postMessage: (id: string, bodyText: string) =>
    request<Message>(`/activities/${id}/messages`, { method: 'POST', json: { body: bodyText } }),

  photos: (id: string) => request<Photo[]>(`/activities/${id}/photos`),
  uploadPhoto: async (id: string, uri: string, mimeType = 'image/jpeg'): Promise<Photo> => {
    // expo-file-system handles local-file multipart uploads reliably in Expo Go,
    // unlike fetch + FormData (which silently fails for file:// URIs).
    const res = await FileSystem.uploadAsync(`${API_BASE}/activities/${id}/photos`, uri, {
      httpMethod: 'POST',
      uploadType: FileSystem.FileSystemUploadType.MULTIPART,
      fieldName: 'file',
      // The API checks this against the file's actual bytes.
      mimeType,
      headers: authToken ? { Authorization: `Bearer ${authToken}` } : {},
    });
    if (res.status < 200 || res.status >= 300) {
      let detail = `HTTP ${res.status}`;
      try {
        detail = JSON.parse(res.body).detail ?? detail;
      } catch {
        // ignore
      }
      throw new ApiError(res.status, detail);
    }
    return JSON.parse(res.body) as Photo;
  },
  patchPhoto: (photoId: string, visibility: string) =>
    request<Photo>(`/photos/${photoId}`, { method: 'PATCH', json: { visibility } }),
  memories: () => request<Memory[]>('/me/memories'),

  blocks: () => request<{ user_id: string; display_name: string | null }[]>('/blocks'),
  block: (blocked_id: string) =>
    request<{ detail: string }>('/blocks', { method: 'POST', json: { blocked_id } }),
  unblock: (userId: string) => request<null>(`/blocks/${userId}`, { method: 'DELETE' }),
  report: (body: { target_type: string; target_id: string; reason: string; detail?: string }) =>
    request<{ id: string; state: string }>('/reports', { method: 'POST', json: body }),
};
