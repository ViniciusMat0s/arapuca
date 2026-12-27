import { cleanup, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { App } from './App';

const authenticated = {
  user: {
    id: 'fce39c34-a017-4fd1-9717-f77dbed2322c',
    email: 'researcher@example.invalid',
    display_name: 'Synthetic Researcher',
    roles: ['researcher'],
  },
  csrf_token: 'synthetic-csrf-token-not-a-secret',
};

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  window.history.replaceState({}, '', '/');
});

describe('AuthLab application shell', () => {
  it('shows the public login page and validates fields before a request', async () => {
    const user = userEvent.setup();
    const request = vi.fn();
    vi.stubGlobal('fetch', request);
    window.history.replaceState({}, '', '/login');
    render(<App />);

    expect(screen.getByRole('heading', { name: 'Entrar no AuthLab' })).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /entrar com segurança/i }));
    expect(await screen.findByText('Informe um e-mail válido.')).toBeInTheDocument();
    expect(request).not.toHaveBeenCalled();
  });

  it('authenticates with same-origin credentials and never persists the session token', async () => {
    const user = userEvent.setup();
    const request = vi.fn()
      .mockResolvedValueOnce(new Response(JSON.stringify(authenticated), { status: 200 }))
      .mockResolvedValueOnce(new Response(null, { status: 204 }));
    vi.stubGlobal('fetch', request);
    window.history.replaceState({}, '', '/login');
    render(<App />);

    await user.type(screen.getByLabelText('E-mail'), 'researcher@example.invalid');
    await user.type(screen.getByLabelText('Senha'), 'synthetic password for UI tests');
    await user.click(screen.getByRole('button', { name: /entrar com segurança/i }));
    expect(await screen.findByRole('heading', { name: 'Dashboard' })).toBeInTheDocument();
    expect(request.mock.calls[0]?.[0]).toBe('/api/auth/login');
    expect(request.mock.calls[0]?.[1]).toMatchObject({ credentials: 'same-origin', method: 'POST' });
    expect(window.localStorage.length).toBe(0);
    expect(window.sessionStorage.length).toBe(0);

    await user.click(screen.getByRole('button', { name: 'Sair da conta' }));
    expect(await screen.findByRole('heading', { name: 'Entrar no AuthLab' })).toBeInTheDocument();
    expect(request.mock.calls[1]?.[1]).toMatchObject({ credentials: 'same-origin', method: 'POST' });
    expect(new Headers(request.mock.calls[1]?.[1]?.headers).get('X-CSRF-Token')).toBe(authenticated.csrf_token);
  });

  it('shows a generic message for a denied login without rendering server detail', async () => {
    const user = userEvent.setup();
    const request = vi.fn().mockResolvedValue(new Response(JSON.stringify({ detail: 'private backend diagnostic' }), { status: 401 }));
    vi.stubGlobal('fetch', request);
    window.history.replaceState({}, '', '/login');
    render(<App />);

    await user.type(screen.getByLabelText('E-mail'), 'researcher@example.invalid');
    await user.type(screen.getByLabelText('Senha'), 'synthetic password for UI tests');
    await user.click(screen.getByRole('button', { name: /entrar com segurança/i }));
    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('A autenticação não foi aceita. Verifique suas credenciais e o código de verificação.');
    expect(alert).not.toHaveTextContent('private backend diagnostic');
    expect(screen.queryByRole('heading', { name: 'Dashboard' })).not.toBeInTheDocument();
  });

  it('redirects unauthenticated users away from protected pages', () => {
    window.history.replaceState({}, '', '/findings');
    render(<App />);
    expect(screen.getByRole('heading', { name: 'Entrar no AuthLab' })).toBeInTheDocument();
  });
});
