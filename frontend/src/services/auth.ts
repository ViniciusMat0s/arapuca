import type { AuthenticatedResponse, ClientSession, LoginRequest, SessionUser } from '../types/auth';
import { apiRequest } from './api';

export const authService = {
  login(input: LoginRequest): Promise<AuthenticatedResponse> {
    return apiRequest<AuthenticatedResponse>('/auth/login', {
      method: 'POST',
      json: input,
    });
  },

  logout(csrfToken: string): Promise<void> {
    return apiRequest<void>('/auth/logout', { method: 'POST' }, csrfToken);
  },

  currentUser(): Promise<SessionUser> {
    return apiRequest<SessionUser>('/auth/me');
  },

  async currentSession(signal?: AbortSignal): Promise<ClientSession> {
    const user = await apiRequest<SessionUser>('/auth/me', { signal });
    const csrf = await apiRequest<{ csrf_token: string }>('/auth/session/csrf', {
      method: 'POST',
      signal,
    });
    return { user, csrfToken: csrf.csrf_token };
  },
};
