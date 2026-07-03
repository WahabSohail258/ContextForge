// src/lib/api.ts — Typed API client using axios

import axios, { AxiosInstance, AxiosError } from 'axios';

const API_BASE = process.env.NEXT_PUBLIC_API_URL || '';

// ── Axios instance ────────────────────────────────────────────────────────────
export const apiClient: AxiosInstance = axios.create({
  baseURL: `${API_BASE}/api/v1`,
  headers: { 'Content-Type': 'application/json' },
  timeout: 30000,
});

// ── Auth token injection ───────────────────────────────────────────────────────
apiClient.interceptors.request.use((config) => {
  if (typeof window !== 'undefined') {
    const token = localStorage.getItem('access_token');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
  }
  return config;
});

// ── Auto-refresh on 401 ────────────────────────────────────────────────────────
apiClient.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    if (error.response?.status === 401 && typeof window !== 'undefined') {
      const refreshToken = localStorage.getItem('refresh_token');
      if (refreshToken) {
        try {
          const resp = await axios.post(`${API_BASE}/api/v1/auth/refresh`, {
            refresh_token: refreshToken,
          });
          const { access_token, refresh_token } = resp.data;
          localStorage.setItem('access_token', access_token);
          localStorage.setItem('refresh_token', refresh_token);

          // Retry original request
          if (error.config) {
            error.config.headers.Authorization = `Bearer ${access_token}`;
            return axios(error.config);
          }
        } catch {
          // Refresh failed — log out
          localStorage.removeItem('access_token');
          localStorage.removeItem('refresh_token');
          // Auth bypassed — do nothing
        }
      }
    }
    return Promise.reject(error);
  }
);

// ── Type definitions ──────────────────────────────────────────────────────────

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
}

export interface UserProfile {
  id: string;
  email: string;
  username: string;
  full_name: string | null;
  is_active: boolean;
  created_at: string;
}

export interface DocumentRecord {
  id: string;
  filename: string;
  original_filename: string;
  file_type: string;
  file_size: number;
  status: 'pending' | 'processing' | 'ready' | 'error';
  page_count: number;
  chunk_count: number;
  has_images: boolean;
  has_tables: boolean;
  ocr_applied: boolean;
  compression_ratio: number;
  summary: string | null;
  keywords: string[] | null;
  created_at: string;
  updated_at: string;
}

export interface Citation {
  document_id: string;
  filename: string;
  original_filename: string;
  page: number;
  chunk: string;
  score: number;
}

export interface MessageRecord {
  id: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  citations: Citation[] | null;
  token_count: number;
  created_at: string;
}

export interface ConversationRecord {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
  message_count: number;
}

export interface ConversationDetail extends ConversationRecord {
  messages: MessageRecord[];
}

export interface SearchResult {
  document_id: string;
  filename: string;
  original_filename: string;
  chunk_text: string;
  score: number;
  page: number | null;
  chunk_index: number;
  has_image: boolean;
  file_type: string;
}

export interface AnalyticsDashboard {
  summary: {
    total_queries: number;
    total_documents: number;
    total_messages: number;
    avg_latency_ms: number;
    avg_confidence_score: number;
    avg_compression_ratio: number;
    total_input_tokens: number;
    total_output_tokens: number;
  };
  latency_trend: Array<{
    timestamp: string;
    total_latency_ms: number;
    retrieval_latency_ms: number;
    llm_latency_ms: number;
  }>;
  compression_trend: Array<{
    timestamp: string;
    compression_ratio: number;
    tokens_before: number;
    tokens_after: number;
  }>;
  confidence_distribution: Array<{ range: string; count: number }>;
  top_documents: Array<{
    document_id: string;
    filename: string;
    retrieval_count: number;
  }>;
  recent_queries: Array<{
    id: string;
    timestamp: string;
    latency_ms: number;
    confidence: number;
    retrieved_docs: number;
    compression_ratio: number;
  }>;
}

// ── API functions ─────────────────────────────────────────────────────────────

export const authApi = {
  register: (data: { email: string; username: string; password: string; full_name?: string }) =>
    apiClient.post<TokenResponse>('/auth/register', data).then((r) => r.data),

  login: (data: { email: string; password: string }) =>
    apiClient.post<TokenResponse>('/auth/login', data).then((r) => r.data),

  refresh: (refresh_token: string) =>
    apiClient.post<TokenResponse>('/auth/refresh', { refresh_token }).then((r) => r.data),

  getMe: () => apiClient.get<UserProfile>('/auth/me').then((r) => r.data),

  updateProfile: (data: { full_name?: string; username?: string }) =>
    apiClient.put<UserProfile>('/auth/me', data).then((r) => r.data),
};

export const documentsApi = {
  upload: (files: File[], onProgress?: (pct: number) => void) => {
    const form = new FormData();
    files.forEach((f) => form.append('files', f));
    return apiClient
      .post<{ uploaded: DocumentRecord[]; failed: Array<{ filename: string; reason: string }> }>(
        '/documents/upload',
        form,
        {
          headers: { 'Content-Type': 'multipart/form-data' },
          onUploadProgress: (e) => {
            if (e.total && onProgress) {
              onProgress(Math.round((e.loaded / e.total) * 100));
            }
          },
        }
      )
      .then((r) => r.data);
  },

  list: () => apiClient.get<DocumentRecord[]>('/documents').then((r) => r.data),

  get: (id: string) => apiClient.get<DocumentRecord>(`/documents/${id}`).then((r) => r.data),

  delete: (id: string) => apiClient.delete(`/documents/${id}`),

  getStatus: (id: string) =>
    apiClient
      .get<{ id: string; status: string; error: string | null; chunk_count: number }>(
        `/documents/${id}/status`
      )
      .then((r) => r.data),
};

export const chatApi = {
  sendMessage: (data: {
    message: string;
    conversation_id?: string;
    document_ids?: string[];
  }) => apiClient.post('/chat/', data).then((r) => r.data),

  listConversations: () =>
    apiClient.get<ConversationRecord[]>('/chat/conversations').then((r) => r.data),

  createConversation: () =>
    apiClient.post<ConversationRecord>('/chat/conversations').then((r) => r.data),

  getConversation: (id: string) =>
    apiClient.get<ConversationDetail>(`/chat/conversations/${id}`).then((r) => r.data),

  deleteConversation: (id: string) => apiClient.delete(`/chat/conversations/${id}`),
};

export const searchApi = {
  semantic: (data: { query: string; top_k?: number; document_ids?: string[] }) =>
    apiClient
      .post<{ query: string; results: SearchResult[]; total: number; search_type: string }>(
        '/search/semantic',
        data
      )
      .then((r) => r.data),

  hybrid: (data: { query: string; top_k?: number; document_ids?: string[] }) =>
    apiClient
      .post<{ query: string; results: SearchResult[]; total: number; search_type: string }>(
        '/search/hybrid',
        data
      )
      .then((r) => r.data),
};

export const analyticsApi = {
  getDashboard: (days?: number) =>
    apiClient
      .get<AnalyticsDashboard>('/analytics/dashboard', { params: { days } })
      .then((r) => r.data),
};
