const BASE = import.meta.env.VITE_API_URL || '';

export type Status = 'PENDING' | 'IN_REVIEW' | 'APPROVED' | 'REJECTED' | 'CONTACTED';

export interface KimRequest {
  id: string;
  type: 'room' | 'activity' | 'partnership' | 'contact';
  payload: Record<string, unknown>;
  status: Status;
  admin_note?: string;
  channel?: string;
  contact_phone?: string;
  created_at: string;
}

export interface Overview {
  total_requests: number;
  pending: number;
  by_status: Record<string, number>;
  activities: number;
  rooms: number;
  conversations: number;
  recent: KimRequest[];
}

export interface Conversation {
  session_id: string;
  messages: number;
  last_content: string;
  last_at: string | null;
}

const TOKEN_KEY = 'kim.admin.token';

export const tokenStore = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (value: string) => localStorage.setItem(TOKEN_KEY, value),
  clear: () => localStorage.removeItem(TOKEN_KEY),
};

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = tokenStore.get();
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string> | undefined),
  };
  if (token) headers.Authorization = `Bearer ${token}`;

  const response = await fetch(`${BASE}${path}`, {...options, headers});
  if (response.status === 401) {
    tokenStore.clear();
    throw new Error('Session expirée, reconnectez-vous.');
  }
  if (!response.ok) {
    const text = await response.text();
    throw new Error(text || `Erreur ${response.status}`);
  }
  return response.json() as Promise<T>;
}

export const api = {
  login: (username: string, password: string) =>
    request<{token: string; user: string}>('/api/admin/login', {
      method: 'POST',
      body: JSON.stringify({username, password}),
    }),
  overview: () => request<Overview>('/api/admin/overview'),
  requests: (status?: string) =>
    request<KimRequest[]>(`/api/admin/requests${status ? `?status=${status}` : ''}`),
  update: (id: string, status: Status, admin_note = '') =>
    request<{id: string; status: Status}>(`/api/admin/requests/${id}`, {
      method: 'POST',
      body: JSON.stringify({status, admin_note}),
    }),
  conversations: () => request<Conversation[]>('/api/admin/conversations'),
  health: () => request<Record<string, unknown>>('/api/health'),
};
