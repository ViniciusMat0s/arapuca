export type ApiErrorKind = 'unauthorized' | 'forbidden' | 'not-found' | 'conflict' | 'invalid' | 'server' | 'network';

const messages: Record<ApiErrorKind, string> = {
  unauthorized: 'A autenticação não foi aceita. Verifique suas credenciais e o código de verificação.',
  forbidden: 'Você não tem permissão para acessar este recurso.',
  'not-found': 'O recurso solicitado não foi encontrado.',
  conflict: 'A operação conflita com o estado atual. Atualize e tente novamente.',
  invalid: 'Confira os campos informados e tente novamente.',
  server: 'O serviço não conseguiu concluir a solicitação. Tente novamente mais tarde.',
  network: 'Não foi possível conectar ao serviço. Verifique a conexão e tente novamente.',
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

function kindForStatus(status: number): ApiErrorKind {
  if (status === 401) return 'unauthorized';
  if (status === 403) return 'forbidden';
  if (status === 404) return 'not-found';
  if (status === 409) return 'conflict';
  if (status === 422) return 'invalid';
  return 'server';
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {},
  csrfToken?: string,
): Promise<T> {
  const headers = new Headers(options.headers);
  if (options.body !== undefined && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }
  if (csrfToken) headers.set('X-CSRF-Token', csrfToken);

  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      ...options,
      credentials: 'same-origin',
      headers,
    });
  } catch {
    throw new ApiError(null, 'network');
  }

  if (!response.ok) throw new ApiError(response.status, kindForStatus(response.status));
  if (response.status === 204) return undefined as T;

  try {
    return (await response.json()) as T;
  } catch {
    throw new ApiError(response.status, 'server');
  }
}
