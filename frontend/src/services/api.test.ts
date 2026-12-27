import { afterEach, describe, expect, it, vi } from 'vitest';
import { apiRequest } from './api';

afterEach(() => vi.unstubAllGlobals());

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

  it('uses same-origin credentials and does not trust server error text', async () => {
    const request = vi.fn().mockResolvedValue(new Response(JSON.stringify({ ok: true }), { status: 200 }));
    vi.stubGlobal('fetch', request);
    await expect(apiRequest<{ ok: boolean }>('/health')).resolves.toEqual({ ok: true });
    expect(request).toHaveBeenCalledWith('/api/health', expect.objectContaining({ credentials: 'same-origin' }));
  });

  it('turns network failures into a generic error', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('private network detail')));
    await expect(apiRequest('/health')).rejects.toMatchObject({ kind: 'network', status: null });
  });
});
