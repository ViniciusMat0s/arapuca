export type ApiErrorKind =
  | 'unauthorized'
  | 'forbidden'
  | 'not-found'
  | 'conflict'
  | 'invalid'
  | 'server'
  | 'network'
  | 'timeout'
  | 'cancelled';

const messages: Record<ApiErrorKind, string> = {
  unauthorized: 'A autenticação não foi aceita ou sua sessão terminou. Verifique os dados e entre novamente.',
  forbidden: 'Você não tem permissão para acessar este recurso.',
  'not-found': 'O recurso solicitado não foi encontrado.',
  conflict: 'A operação conflita com o estado atual. Atualize e tente novamente.',
  invalid: 'Confira os campos informados e tente novamente.',
  server: 'O serviço não conseguiu concluir a solicitação. Tente novamente mais tarde.',
  network: 'Não foi possível conectar ao serviço. Verifique a conexão e tente novamente.',
  timeout: 'O serviço demorou demais para responder. Tente novamente.',
  cancelled: 'A solicitação foi cancelada.',
};

export class ApiError extends Error {
  constructor(
    readonly status: number | null,
    readonly kind: ApiErrorKind,
  ) {
    super(messages[kind]);
    this.name = 'ApiError';
  }
}

export interface ApiRequestOptions extends Omit<RequestInit, 'body'> {
  json?: unknown;
  timeoutMs?: number;
}

function configuredBasePath(): string {
  const base = import.meta.env.VITE_API_BASE_URL?.trim() || '/api';
  const normalized = base.replace(/\/+$/, '');
  if (
    !base.startsWith('/') ||
    base.startsWith('//') ||
    /[?#\\]/.test(base) ||
    normalized.length === 0 ||
    normalized.split('/').some((segment) => segment === '.' || segment === '..')
  ) {
    throw new Error('VITE_API_BASE_URL must be a same-origin path without query or fragment.');
  }
  return normalized;
}

const API_BASE = configuredBasePath();
const DEFAULT_TIMEOUT_MS = 10_000;

function kindForStatus(status: number): ApiErrorKind {
  if (status === 401) return 'unauthorized';
  if (status === 403) return 'forbidden';
  if (status === 404) return 'not-found';
  if (status === 409) return 'conflict';
  if (status === 422) return 'invalid';
  return 'server';
}

function notifyUnauthorized(path: string): void {
  if (path === '/auth/login' || typeof window === 'undefined') return;
  window.dispatchEvent(new Event('authlab:unauthorized'));
}

export async function apiRequest<T>(
  path: string,
  options: ApiRequestOptions = {},
  csrfToken?: string,
): Promise<T> {
  if (!path.startsWith('/') || path.startsWith('//') || /[#\\]/.test(path)) {
    throw new ApiError(null, 'invalid');
  }

  const { json, timeoutMs = DEFAULT_TIMEOUT_MS, signal: callerSignal, ...request } = options;
  if (!Number.isFinite(timeoutMs) || timeoutMs <= 0) throw new ApiError(null, 'invalid');

  const headers = new Headers(request.headers);
  headers.set('Accept', 'application/json');
  let body: string | undefined;
  if (Object.hasOwn(options, 'json')) {
    try {
      body = JSON.stringify(json);
    } catch {
      throw new ApiError(null, 'invalid');
    }
    if (body === undefined) throw new ApiError(null, 'invalid');
    headers.set('Content-Type', 'application/json');
  }
  if (csrfToken) headers.set('X-CSRF-Token', csrfToken);

  const controller = new AbortController();
  let timedOut = false;
  const onCallerAbort = () => controller.abort(callerSignal?.reason);
  if (callerSignal?.aborted) onCallerAbort();
  else callerSignal?.addEventListener('abort', onCallerAbort, { once: true });
  const timer = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeoutMs);

  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      ...request,
      body,
      credentials: 'same-origin',
      headers,
      signal: controller.signal,
    });
  } catch {
    if (timedOut) throw new ApiError(null, 'timeout');
    if (callerSignal?.aborted) throw new ApiError(null, 'cancelled');
    throw new ApiError(null, 'network');
  } finally {
    clearTimeout(timer);
    callerSignal?.removeEventListener('abort', onCallerAbort);
  }

  if (!response.ok) {
    if (response.status === 401) notifyUnauthorized(path);
    throw new ApiError(response.status, kindForStatus(response.status));
  }
  if (response.status === 204) return undefined as T;

  try {
    return (await response.json()) as T;
  } catch {
    throw new ApiError(response.status, 'server');
  }
}
