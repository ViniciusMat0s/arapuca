import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { useState } from 'react';
import { BrowserRouter, Navigate, Outlet, Route, Routes } from 'react-router-dom';
import { AuthenticatedLayout } from '../layouts/AuthenticatedLayout';
import { PublicLayout } from '../layouts/PublicLayout';
import { ToastProvider } from '../hooks/useToast';
import { AuthProvider, useAuth } from '../hooks/useAuth';
import { AccessHelpPage } from '../pages/AccessHelpPage';
import { DashboardPage } from '../pages/DashboardPage';
import { LoginPage } from '../pages/LoginPage';
import { NotFoundPage } from '../pages/NotFoundPage';
import { ResourcePage } from '../pages/ResourcePages';

function RequireSession() {
  const { isAuthenticated, isLoading, hasSessionError, retrySession } = useAuth();
  if (isLoading) return <main className="session-status" role="status">Verificando sessão…</main>;
  if (hasSessionError) {
    return (
      <main className="session-status" role="alert">
        <p>Não foi possível verificar sua sessão. Tente novamente.</p>
        <button className="button button-primary" onClick={() => void retrySession()} type="button">Tentar novamente</button>
      </main>
    );
  }
  return isAuthenticated ? <Outlet /> : <Navigate replace to="/login" />;
}

export function App() {
  const [queryClient] = useState(() => new QueryClient({
    defaultOptions: { queries: { retry: false, refetchOnWindowFocus: false, staleTime: 30_000 } },
  }));

  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <ToastProvider>
          <BrowserRouter>
            <Routes>
              <Route element={<PublicLayout />}>
                <Route element={<LoginPage />} path="/login" />
                <Route element={<AccessHelpPage />} path="/access-help" />
              </Route>
              <Route element={<RequireSession />}>
                <Route element={<AuthenticatedLayout />}>
                  <Route element={<DashboardPage />} path="/" />
                  <Route element={<DashboardPage />} path="/dashboard" />
                  <Route element={<ResourcePage resource="environments" />} path="/environments" />
                  <Route element={<ResourcePage resource="targets" />} path="/targets" />
                  <Route element={<ResourcePage resource="campaigns" />} path="/campaigns" />
                  <Route element={<ResourcePage resource="workers" />} path="/workers" />
                  <Route element={<ResourcePage resource="analysis" />} path="/analysis" />
                  <Route element={<ResourcePage resource="findings" />} path="/findings" />
                  <Route element={<ResourcePage resource="reports" />} path="/reports" />
                </Route>
              </Route>
              <Route element={<NotFoundPage />} path="*" />
            </Routes>
          </BrowserRouter>
        </ToastProvider>
      </AuthProvider>
    </QueryClientProvider>
  );
}
