import type { ApiErrorBody } from "@shared/api";

export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
    public fields?: { field: string; message: string }[],
  ) {
    super(message);
  }
}

let tokenGetter: () => string | null = () => null;
export function setTokenGetter(fn: () => string | null) {
  tokenGetter = fn;
}

export async function api<T>(path: string, init: RequestInit & { json?: unknown } = {}): Promise<T> {
  const headers = new Headers(init.headers);
  const token = tokenGetter();
  if (token) headers.set("X-Device-Token", token);
  let body = init.body;
  if (init.json !== undefined) {
    headers.set("content-type", "application/json");
    body = JSON.stringify(init.json);
  }
  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, { ...init, headers, body });
  } catch {
    throw new ApiError(0, `can't reach the resonance server at ${API_URL}. is the api running?`);
  }
  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const err = (data as ApiErrorBody | null)?.error;
    throw new ApiError(res.status, err?.message ?? `request failed (${res.status})`, err?.fields);
  }
  return data as T;
}

export function wsUrl(path: string, params: Record<string, string>) {
  // an empty API_URL means same origin (the single-container deploy)
  const u = new URL(path, (API_URL || window.location.origin).replace(/^http/, "ws"));
  for (const [k, v] of Object.entries(params)) u.searchParams.set(k, v);
  return u.toString();
}
