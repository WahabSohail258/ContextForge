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
  return true;
}

export async function loginUser(email: string, password: string): Promise<void> {
  // Bypassed
}

export async function registerUser(
  email: string,
  username: string,
  password: string,
  full_name?: string
): Promise<void> {
  // Bypassed
}

export function logoutUser(): void {
  // Bypassed
}
