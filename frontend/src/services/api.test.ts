import { afterEach, describe, expect, it, vi } from 'vitest';
import { apiRequest } from './api';

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe('apiRequest', () => {
  it.each([
    [401, 'unauthorized'],
    [403, 'forbidden'],
    [404, 'not-found'],
    [409, 'conflict'],
    [422, 'invalid'],
    [500, 'server'],
  ] as const)('maps HTTP %s to a safe user-facing error', async (status, kind) => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify({ detail: 'private server detail' }), { status })));
    await expect(apiRequest('/test')).rejects.toMatchObject({ status, kind });
    await expect(apiRequest('/test')).rejects.not.toThrow('private server detail');
  });

  it('uses same-origin credentials, safe JSON serialization and a CSRF header', async () => {
    const request = vi.fn().mockResolvedValue(new Response(JSON.stringify({ ok: true }), { status: 200 }));
    vi.stubGlobal('fetch', request);
    await expect(apiRequest<{ ok: boolean }>('/test', { method: 'POST', json: { sample: 'synthetic' } }, 'csrf-memory-value'))
      .resolves.toEqual({ ok: true });
    expect(request).toHaveBeenCalledWith('/api/test', expect.objectContaining({
      credentials: 'same-origin',
      method: 'POST',
      body: '{"sample":"synthetic"}',
      headers: expect.objectContaining({}),
    }));
    const init = request.mock.calls[0]?.[1] as RequestInit;
    expect(new Headers(init.headers).get('X-CSRF-Token')).toBe('csrf-memory-value');
    expect(new Headers(init.headers).get('Content-Type')).toBe('application/json');
  });

  it('returns undefined for 204 and does not require JSON', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(null, { status: 204 })));
    await expect(apiRequest<void>('/auth/logout', { method: 'POST' })).resolves.toBeUndefined();
  });

  it('turns network failures into a generic error', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('private network detail')));
    await expect(apiRequest('/test')).rejects.toMatchObject({ kind: 'network', status: null });
  });

  it('aborts requests at the configured timeout', async () => {
    vi.useFakeTimers();
    vi.stubGlobal('fetch', vi.fn((_input: RequestInfo | URL, init?: RequestInit) => new Promise((_resolve, reject) => {
      init?.signal?.addEventListener('abort', () => reject(new DOMException('aborted', 'AbortError')), { once: true });
    })));
    const pending = apiRequest('/slow', { timeoutMs: 25 });
    const rejected = expect(pending).rejects.toMatchObject({ kind: 'timeout' });
    await vi.advanceTimersByTimeAsync(25);
    await rejected;
  });

  it('forwards caller cancellation', async () => {
    const controller = new AbortController();
    vi.stubGlobal('fetch', vi.fn((_input: RequestInfo | URL, init?: RequestInit) => new Promise((_resolve, reject) => {
      init?.signal?.addEventListener('abort', () => reject(new DOMException('aborted', 'AbortError')), { once: true });
    })));
    const pending = apiRequest('/cancel', { signal: controller.signal });
    controller.abort();
    await expect(pending).rejects.toMatchObject({ kind: 'cancelled' });
  });

  it('notifies the app about expired authenticated sessions without redirecting login failures', async () => {
    const handler = vi.fn();
    window.addEventListener('authlab:unauthorized', handler);
    const request = vi.fn().mockResolvedValue(new Response('{}', { status: 401 }));
    vi.stubGlobal('fetch', request);
    await expect(apiRequest('/auth/login', { method: 'POST', json: {} })).rejects.toMatchObject({ kind: 'unauthorized' });
    expect(handler).not.toHaveBeenCalled();
    await expect(apiRequest('/auth/me')).rejects.toMatchObject({ kind: 'unauthorized' });
    expect(handler).toHaveBeenCalledTimes(1);
    window.removeEventListener('authlab:unauthorized', handler);
  });

  it('rejects unsafe URL paths and unserializable JSON before calling fetch', async () => {
    const request = vi.fn();
    vi.stubGlobal('fetch', request);
    const circular: { self?: unknown } = {};
    circular.self = circular;
    await expect(apiRequest('https://elsewhere.invalid')).rejects.toMatchObject({ kind: 'invalid' });
    await expect(apiRequest('/test', { method: 'POST', json: circular })).rejects.toMatchObject({ kind: 'invalid' });
    expect(request).not.toHaveBeenCalled();
  });
});
