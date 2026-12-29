import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { createContext, useContext, useEffect, useMemo, type ReactNode } from 'react';
import { authService } from '../services/auth';
import { ApiError } from '../services/api';
import type { ClientSession, LoginRequest } from '../types/auth';

const sessionKey = ['auth', 'session'] as const;

function clearPrincipalQueries(queryClient: ReturnType<typeof useQueryClient>): void {
  queryClient.removeQueries({ predicate: ({ queryKey }) => queryKey[0] !== 'auth' });
}

interface AuthContextValue {
  session: ClientSession | null;
  user: ClientSession['user'] | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  hasSessionError: boolean;
  login(input: LoginRequest): Promise<void>;
  logout(): Promise<void>;
  retrySession(): Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const sessionQuery = useQuery({
    queryKey: sessionKey,
    queryFn: async ({ signal }): Promise<ClientSession | null> => {
      try {
        return await authService.currentSession(signal);
      } catch (error) {
        if (error instanceof ApiError && error.kind === 'unauthorized') return null;
        throw error;
      }
    },
    retry: false,
    refetchOnWindowFocus: false,
    staleTime: Infinity,
  });

  const loginMutation = useMutation({
    mutationFn: authService.login,
    onSuccess: (result) => {
      clearPrincipalQueries(queryClient);
      queryClient.setQueryData<ClientSession>(sessionKey, {
        user: result.user,
        csrfToken: result.csrf_token,
      });
    },
  });

  const logoutMutation = useMutation({
    mutationFn: async () => {
      const session = queryClient.getQueryData<ClientSession | null>(sessionKey);
      if (session) await authService.logout(session.csrfToken);
    },
    onSuccess: () => {
      clearPrincipalQueries(queryClient);
      queryClient.setQueryData<ClientSession | null>(sessionKey, null);
    },
    onError: (error) => {
      if (error instanceof ApiError && error.kind === 'unauthorized') {
        clearPrincipalQueries(queryClient);
        queryClient.setQueryData<ClientSession | null>(sessionKey, null);
      }
    },
  });

  useEffect(() => {
    const clearExpiredSession = () => {
      if (queryClient.getQueryData<ClientSession | null>(sessionKey)) {
        clearPrincipalQueries(queryClient);
        queryClient.setQueryData<ClientSession | null>(sessionKey, null);
      }
    };
    window.addEventListener('authlab:unauthorized', clearExpiredSession);
    return () => window.removeEventListener('authlab:unauthorized', clearExpiredSession);
  }, [queryClient]);

  const session = sessionQuery.data ?? null;
  const value = useMemo<AuthContextValue>(
    () => ({
      session,
      user: session?.user ?? null,
      isAuthenticated: session !== null,
      isLoading: sessionQuery.isPending,
      hasSessionError: sessionQuery.isError,
      async login(input) {
        await loginMutation.mutateAsync(input);
      },
      async logout() {
        await logoutMutation.mutateAsync();
      },
      async retrySession() {
        await sessionQuery.refetch();
      },
    }),
    [loginMutation, logoutMutation, session, sessionQuery],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (context === null) throw new Error('useAuth must be used inside AuthProvider');
  return context;
}
