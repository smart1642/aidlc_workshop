// fetch wrapper (11-web.md 5 · 7): `X-Auth-Token`, `x-amz-content-sha256` for POST/PUT (OAC
// signs the body hash), one retry after a forced token refresh on 401, `X-Query-Id`.
import type { TokenSource } from "../auth/tokens";

export const TOKEN_HEADER = "X-Auth-Token";
export const HASH_HEADER = "x-amz-content-sha256";
export const QUERY_ID_HEADER = "X-Query-Id";

const SIGNED_METHODS = new Set(["POST", "PUT"]);
const RETRYABLE_CODES = new Set(["UNAVAILABLE", "THROTTLED"]);

export type Digest = (text: string) => Promise<string>;

export async function sha256Hex(text: string): Promise<string> {
  const bytes = new TextEncoder().encode(text);
  const hash = await globalThis.crypto.subtle.digest("SHA-256", bytes);
  return Array.from(new Uint8Array(hash), (b) => b.toString(16).padStart(2, "0")).join("");
}

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly detail: string | undefined;
  readonly retryable: boolean;
  readonly queryId: string | null;

  constructor(
    status: number,
    code: string,
    message: string,
    detail?: string,
    queryId: string | null = null,
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.detail = detail;
    this.queryId = queryId;
    this.retryable = status >= 500 || RETRYABLE_CODES.has(code);
  }
}

/** `{"error": {"code", "message", "detail"?}}` (05-contracts.md 7.3) -> ApiError. */
export async function errorFrom(response: Response): Promise<ApiError> {
  const queryId = response.headers.get(QUERY_ID_HEADER);
  let code = response.status === 401 || response.status === 403 ? "FORBIDDEN" : "UNAVAILABLE";
  let message = "요청을 처리하지 못했어요.";
  let detail: string | undefined;
  try {
    const body = (await response.json()) as { error?: Record<string, unknown> };
    const error = body.error;
    if (error && typeof error.code === "string") code = error.code;
    if (error && typeof error.message === "string") message = error.message;
    if (error && typeof error.detail === "string") detail = error.detail;
  } catch {
    // not our JSON (a CloudFront page, an empty body): keep the defaults
  }
  return new ApiError(response.status, code, message, detail, queryId);
}

export interface RequestOptions {
  method?: string;
  body?: unknown;
  signal?: AbortSignal;
}

export interface ApiClient {
  request(path: string, options?: RequestOptions): Promise<Response>;
}

export interface ClientOptions {
  tokens: TokenSource;
  fetcher?: typeof fetch;
  digest?: Digest;
  /** Called when the second try is 401 too (or there is no token): back to the login screen. */
  onUnauthorized?: () => void;
}

export function createApiClient(options: ClientOptions): ApiClient {
  const fetcher = options.fetcher ?? ((input, init) => fetch(input, init));
  const digest = options.digest ?? sha256Hex;

  async function attempt(
    path: string,
    request: RequestOptions,
    forceRefresh: boolean,
  ): Promise<Response> {
    const method = (request.method ?? "GET").toUpperCase();
    const token = await options.tokens.getToken(forceRefresh);
    if (token === null) {
      options.onUnauthorized?.();
      throw new ApiError(401, "FORBIDDEN", "로그인이 필요해요.", "login");
    }
    const headers: Record<string, string> = { [TOKEN_HEADER]: token };
    const text = request.body === undefined ? undefined : JSON.stringify(request.body);
    if (text !== undefined) headers["Content-Type"] = "application/json";
    if (SIGNED_METHODS.has(method)) {
      // Recomputed on every try (the retry sends the same body with a new token).
      headers[HASH_HEADER] = await digest(text ?? "");
    }
    return fetcher(path, { method, headers, body: text, signal: request.signal });
  }

  return {
    async request(path, request = {}) {
      let response = await attempt(path, request, false);
      if (response.status === 401) {
        response = await attempt(path, request, true);
        if (response.status === 401) {
          options.onUnauthorized?.();
        }
      }
      if (!response.ok) {
        throw await errorFrom(response);
      }
      return response;
    },
  };
}
