import { createContext, useContext, useMemo, useState, type ReactNode } from 'react';
import { authService } from '../services/auth';
import type { LoginRequest, SessionUser } from '../types/auth';

interface AuthContextValue {
  user: SessionUser | null;
  isAuthenticated: boolean;
  login(input: LoginRequest): Promise<void>;
  logout(): Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<SessionUser | null>(null);
  const [csrfToken, setCsrfToken] = useState<string | null>(null);

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      isAuthenticated: user !== null,
      async login(input) {
        const result = await authService.login(input);
        setUser(result.user);
        setCsrfToken(result.csrf_token);
      },
      async logout() {
        if (csrfToken === null) return;
        await authService.logout(csrfToken);
        setUser(null);
        setCsrfToken(null);
      },
    }),
    [csrfToken, user],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (context === null) throw new Error('useAuth must be used inside AuthProvider');
  return context;
}
