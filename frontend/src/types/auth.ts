export type RoleKey = 'administrator' | 'researcher' | 'analyst' | 'auditor';

export interface SessionUser {
  id: string;
  email: string;
  display_name: string;
  roles: RoleKey[];
}

export interface LoginRequest {
  email: string;
  password: string;
  mfa_code?: string;
}

export interface AuthenticatedResponse {
  user: SessionUser;
  csrf_token: string;
}

export interface ClientSession {
  user: SessionUser;
  csrfToken: string;
}
