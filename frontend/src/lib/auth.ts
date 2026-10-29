// src/lib/auth.ts — JWT storage, login/logout helpers

import { authApi, TokenResponse } from './api';

export const AUTH_KEYS = {
  ACCESS: 'access_token',
  REFRESH: 'refresh_token',
  USER: 'user_profile',
} as const;

export function storeTokens(tokens: TokenResponse): void {
  if (typeof window === 'undefined') return;
  localStorage.setItem(AUTH_KEYS.ACCESS, tokens.access_token);
  localStorage.setItem(AUTH_KEYS.REFRESH, tokens.refresh_token);
}

export function clearTokens(): void {
  if (typeof window === 'undefined') return;
  localStorage.removeItem(AUTH_KEYS.ACCESS);
  localStorage.removeItem(AUTH_KEYS.REFRESH);
  localStorage.removeItem(AUTH_KEYS.USER);
}

export function getAccessToken(): string | null {
  if (typeof window === 'undefined') return null;
  return localStorage.getItem(AUTH_KEYS.ACCESS);
}

export function isAuthenticated(): boolean {
  const token = getAccessToken();
  if (!token) return false;

  try {
    const encoded = token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/');
    const padded = encoded.padEnd(Math.ceil(encoded.length / 4) * 4, '=');
    const payload = JSON.parse(atob(padded)) as { exp?: number; type?: string };
    return payload.type === 'access' && (!payload.exp || payload.exp * 1000 > Date.now());
  } catch {
    return false;
  }
}

export async function loginUser(email: string, password: string): Promise<void> {
  const tokens = await authApi.login({ email, password });
  storeTokens(tokens);
}

export async function registerUser(
  email: string,
  username: string,
  password: string,
  full_name?: string
): Promise<void> {
  const tokens = await authApi.register({ email, username, password, full_name });
  storeTokens(tokens);
}

export function logoutUser(): void {
  clearTokens();
}
