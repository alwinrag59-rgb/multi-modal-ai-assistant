import { apiClient } from './api';

export interface UserResponse {
  id: string;
  email: string;
  username: string;
  role: string;
  is_active: boolean;
  is_verified: boolean;
  last_login?: string;
  created_at: string;
  updated_at: string;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
}

/**
 * Registers a new user.
 */
export async function registerUser(email: string, username: string, password: string): Promise<UserResponse> {
  const response = await apiClient.post<UserResponse>('/auth/register', {
    email,
    username,
    password
  });
  return response.data;
}

/**
 * Log in a user with credentials.
 */
export async function loginUser(username_or_email: string, password: string): Promise<TokenResponse> {
  const response = await apiClient.post<TokenResponse>('/auth/login', {
    username_or_email,
    password
  });
  return response.data;
}

/**
 * Refreshes JWT tokens.
 */
export async function refreshUserTokens(refreshToken: string): Promise<TokenResponse> {
  const response = await apiClient.post<TokenResponse>('/auth/refresh', {
    refresh_token: refreshToken
  });
  return response.data;
}

/**
 * Logs out the active user session.
 */
export async function logoutUser(refreshToken?: string): Promise<{ status: string; message: string }> {
  const response = await apiClient.post<{ status: string; message: string }>('/auth/logout', {
    refresh_token: refreshToken
  });
  return response.data;
}

/**
 * Fetches authenticated user profile info.
 */
export async function getAuthenticatedUser(): Promise<UserResponse> {
  const response = await apiClient.get<UserResponse>('/auth/me');
  return response.data;
}
