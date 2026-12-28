import { cleanup, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { App } from './App';
import { apiRequest } from '../services/api';

const authenticated = {
  user: {
    id: 'fce39c34-a017-4fd1-9717-f77dbed2322c',
    email: 'researcher@example.invalid',
    display_name: 'Synthetic Researcher',
    roles: ['researcher'],
  },
  csrf_token: 'synthetic-csrf-token-not-a-secret',
};
const csrf = { csrf_token: 'csrf-refreshed-in-memory' };

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  window.history.replaceState({}, '', '/');
});

describe('AuthLab application shell', () => {
  it('validates login fields after resolving an anonymous session', async () => {
    const user = userEvent.setup();
    const request = vi.fn().mockResolvedValue(new Response('{}', { status: 401 }));
    vi.stubGlobal('fetch', request);
    window.history.replaceState({}, '', '/login');
    render(<App />);

    expect(await screen.findByRole('heading', { name: 'Entrar no AuthLab' })).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /entrar com segurança/i }));
    expect(await screen.findByText('Informe um e-mail válido.')).toBeInTheDocument();
    expect(request).toHaveBeenCalledTimes(1);
    expect(request.mock.calls[0]?.[0]).toBe('/api/auth/me');
  });

  it('restores a cookie session, reacquires CSRF in memory, then logs out safely', async () => {
    const user = userEvent.setup();
    const request = vi.fn()
      .mockResolvedValueOnce(new Response(JSON.stringify(authenticated.user), { status: 200 }))
      .mockResolvedValueOnce(new Response(JSON.stringify(csrf), { status: 200 }))
      .mockResolvedValueOnce(new Response(null, { status: 204 }));
    vi.stubGlobal('fetch', request);
    window.history.replaceState({}, '', '/dashboard');
    render(<App />);

    expect(await screen.findByRole('heading', { name: 'Dashboard' })).toBeInTheDocument();
    expect(request.mock.calls[0]?.[0]).toBe('/api/auth/me');
    expect(request.mock.calls[1]?.[0]).toBe('/api/auth/session/csrf');
    expect(request.mock.calls[1]?.[1]).toMatchObject({ method: 'POST', credentials: 'same-origin' });
    expect(window.localStorage.length).toBe(0);
    expect(window.sessionStorage.length).toBe(0);

    await user.click(screen.getByRole('button', { name: 'Sair da conta' }));
    expect(await screen.findByRole('heading', { name: 'Entrar no AuthLab' })).toBeInTheDocument();
    expect(request.mock.calls[2]?.[1]).toMatchObject({ credentials: 'same-origin', method: 'POST' });
    expect(new Headers(request.mock.calls[2]?.[1]?.headers).get('X-CSRF-Token')).toBe(csrf.csrf_token);
  });

  it('logs in with same-origin credentials and keeps the CSRF value out of web storage', async () => {
    const user = userEvent.setup();
    const request = vi.fn()
      .mockResolvedValueOnce(new Response('{}', { status: 401 }))
      .mockResolvedValueOnce(new Response(JSON.stringify(authenticated), { status: 200 }));
    vi.stubGlobal('fetch', request);
    window.history.replaceState({}, '', '/login');
    render(<App />);

    await user.type(await screen.findByLabelText('E-mail'), 'researcher@example.invalid');
    await user.type(screen.getByLabelText('Senha'), 'synthetic password for UI tests');
    await user.click(screen.getByRole('button', { name: /entrar com segurança/i }));
    expect(await screen.findByRole('heading', { name: 'Dashboard' })).toBeInTheDocument();
    expect(request.mock.calls[1]?.[0]).toBe('/api/auth/login');
    expect(request.mock.calls[1]?.[1]).toMatchObject({ credentials: 'same-origin', method: 'POST' });
    expect(window.localStorage.length).toBe(0);
    expect(window.sessionStorage.length).toBe(0);
  });

  it('shows a generic message for a denied login without rendering server detail', async () => {
    const user = userEvent.setup();
    const request = vi.fn()
      .mockResolvedValueOnce(new Response('{}', { status: 401 }))
      .mockResolvedValueOnce(new Response(JSON.stringify({ detail: 'private backend diagnostic' }), { status: 401 }));
    vi.stubGlobal('fetch', request);
    window.history.replaceState({}, '', '/login');
    render(<App />);

    await user.type(await screen.findByLabelText('E-mail'), 'researcher@example.invalid');
    await user.type(screen.getByLabelText('Senha'), 'synthetic password for UI tests');
    await user.click(screen.getByRole('button', { name: /entrar com segurança/i }));
    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('Verifique os dados e entre novamente');
    expect(alert).not.toHaveTextContent('private backend diagnostic');
    expect(screen.queryByRole('heading', { name: 'Dashboard' })).not.toBeInTheDocument();
  });

  it('clears an expired session and routes to login without a redirect loop', async () => {
    const request = vi.fn()
      .mockResolvedValueOnce(new Response(JSON.stringify(authenticated.user), { status: 200 }))
      .mockResolvedValueOnce(new Response(JSON.stringify(csrf), { status: 200 }))
      .mockResolvedValueOnce(new Response(JSON.stringify({ detail: 'internal' }), { status: 401 }));
    vi.stubGlobal('fetch', request);
    window.history.replaceState({}, '', '/findings');
    render(<App />);
    expect(await screen.findByRole('heading', { name: 'Findings' })).toBeInTheDocument();

    await expect(apiRequest('/findings')).rejects.toMatchObject({ kind: 'unauthorized' });
    expect(await screen.findByRole('heading', { name: 'Entrar no AuthLab' })).toBeInTheDocument();
    expect(window.location.pathname).toBe('/login');
  });

  it('shows an access-denied message for HTTP 403', async () => {
    const request = vi.fn()
      .mockResolvedValueOnce(new Response('{}', { status: 401 }))
      .mockResolvedValueOnce(new Response(JSON.stringify({ detail: 'private permission detail' }), { status: 403 }));
    vi.stubGlobal('fetch', request);
    window.history.replaceState({}, '', '/login');
    render(<App />);
    await screen.findByRole('heading', { name: 'Entrar no AuthLab' });
    await expect(apiRequest('/restricted')).rejects.toThrow('Você não tem permissão para acessar este recurso.');
  });
});
