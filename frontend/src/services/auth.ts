import type { AuthenticatedResponse, LoginRequest, SessionUser } from '../types/auth';
import { apiRequest } from './api';

export const authService = {
  login(input: LoginRequest): Promise<AuthenticatedResponse> {
    return apiRequest<AuthenticatedResponse>('/auth/login', {
      method: 'POST',
      body: JSON.stringify(input),
    });
  },

  logout(csrfToken: string): Promise<void> {
    return apiRequest<void>('/auth/logout', { method: 'POST' }, csrfToken);
  },

  currentUser(): Promise<SessionUser> {
    return apiRequest<SessionUser>('/auth/me');
  },
};
