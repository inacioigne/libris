import "server-only";

import { cookies } from "next/headers";
import {
  authenticatedAccessToken,
  revokeSession,
  sessionCookieName,
} from "@/app/api/auth/session";
import type { ApiRequestOptions, ApiResult } from "./types";

const defaultTimeoutMs = 15_000;
const forbiddenHeaders = new Set(["authorization", "cookie", "cookie2", "proxy-authorization", "host"]);

function apiBaseUrl(): URL {
  const configured = process.env.LIBRIS_API_URL ?? "http://localhost:8000";
  let url: URL;
  try {
    url = new URL(configured);
  } catch {
    throw new Error("invalid API URL");
  }
  if ((url.protocol !== "http:" && url.protocol !== "https:") || url.username || url.password) {
    throw new Error("invalid API URL");
  }
  return url;
}

function buildApiUrl(path: string, query?: ApiRequestOptions["query"]): URL {
  const base = apiBaseUrl();
  if (!path.startsWith("/") || path.startsWith("//") || path.includes("\\") || path.includes("#")) {
    throw new Error("API path must be an internal absolute path");
  }
  const url = new URL(path, base);
  if (url.origin !== base.origin || url.username || url.password) {
    throw new Error("API path must remain on the configured origin");
  }
  for (const [key, value] of Object.entries(query ?? {})) {
    if (value === null || value === undefined) continue;
    url.searchParams.set(key, String(value));
  }
  return url;
}

function buildRequestHeaders(options: ApiRequestOptions, token?: string): Headers {
  const headers = new Headers({ Accept: "application/json" });
  if (options.headers) {
    new Headers(options.headers).forEach((value, name) => {
      if (forbiddenHeaders.has(name.toLowerCase())) throw new Error("unsupported request header");
      headers.set(name, value);
    });
  }
  if (options.json !== undefined) headers.set("Content-Type", "application/json");
  if (token) headers.set("Authorization", `Bearer ${token}`);
  return headers;
}

function safeDetail(value: unknown, depth = 0): unknown {
  if (depth > 4) return undefined;
  if (typeof value === "string") return value.slice(0, 1000);
  if (Array.isArray(value)) return value.slice(0, 50).map((item) => safeDetail(item, depth + 1));
  if (value && typeof value === "object") {
    const safe: Record<string, unknown> = {};
    for (const key of ["detail", "type", "loc", "msg", "code", "message", "field", "issues"]) {
      if (key in value) safe[key] = safeDetail((value as Record<string, unknown>)[key], depth + 1);
    }
    return safe;
  }
  return value === null || typeof value === "number" || typeof value === "boolean" ? value : undefined;
}

async function parseErrorDetail(response: Response): Promise<unknown> {
  try {
    const body: unknown = JSON.parse(await response.text());
    if (body && typeof body === "object" && "detail" in body) return safeDetail((body as { detail: unknown }).detail);
    return undefined;
  } catch {
    return undefined;
  }
}

function failureForStatus(statusCode: number, detail?: unknown): ApiResult<never> {
  switch (statusCode) {
    case 400: return { status: "error", statusCode, reason: "http", ...(detail === undefined ? {} : { detail }) };
    case 401: return { status: "unauthenticated", statusCode };
    case 403: return { status: "forbidden", statusCode };
    case 404: return { status: "not_found", statusCode };
    case 409: return { status: "conflict", statusCode, ...(detail === undefined ? {} : { detail }) };
    case 412: return { status: "precondition_failed", statusCode, ...(detail === undefined ? {} : { detail }) };
    case 422: return { status: "validation_error", statusCode, ...(detail === undefined ? {} : { detail }) };
    case 428: return { status: "precondition_required", statusCode, ...(detail === undefined ? {} : { detail }) };
    default: return { status: "error", statusCode, reason: "http" };
  }
}

async function executeRequest<T>(
  path: string,
  options: ApiRequestOptions = {},
  token?: string,
  revoke?: () => Promise<void>,
): Promise<ApiResult<T>> {
  const method = options.method ?? "GET";
  if (options.json !== undefined && method === "GET") {
    return { status: "error", statusCode: null, reason: "configuration" };
  }
  const timeoutMs = options.timeoutMs ?? defaultTimeoutMs;
  if (!Number.isFinite(timeoutMs) || timeoutMs <= 0) {
    return { status: "error", statusCode: null, reason: "configuration" };
  }

  let url: URL;
  let headers: Headers;
  try {
    url = buildApiUrl(path, options.query);
    headers = buildRequestHeaders(options, token);
  } catch {
    return { status: "error", statusCode: null, reason: "configuration" };
  }
  if (options.signal?.aborted) return { status: "error", statusCode: null, reason: "aborted" };

  const controller = new AbortController();
  let timedOut = false;
  const onAbort = () => controller.abort();
  options.signal?.addEventListener("abort", onAbort, { once: true });
  const timer = setTimeout(() => { timedOut = true; controller.abort(); }, timeoutMs);
  try {
    const response = await fetch(url, {
      method,
      headers,
      ...(options.json === undefined ? {} : { body: JSON.stringify(options.json) }),
      signal: controller.signal,
      cache: "no-store",
      redirect: "error",
    });
    if (!response.ok) {
      const detail = [400, 409, 412, 422, 428].includes(response.status) ? await parseErrorDetail(response) : undefined;
      const result = failureForStatus(response.status, detail);
      if (response.status === 401 && token) await revoke?.().catch(() => undefined);
      return result;
    }
    let data: T;
    if (response.status === 204 || response.status === 205) {
      data = undefined as T;
    } else {
      const text = await response.text();
      if (text.length === 0) data = undefined as T;
      else {
        try { data = JSON.parse(text) as T; }
        catch { return { status: "error", statusCode: response.status, reason: "invalid_response" }; }
      }
    }
    return {
      status: "ok", statusCode: response.status, data,
      etag: response.headers.get("ETag"), location: response.headers.get("Location"),
    };
  } catch {
    if (timedOut) return { status: "error", statusCode: null, reason: "timeout" };
    if (options.signal?.aborted) return { status: "error", statusCode: null, reason: "aborted" };
    return { status: "error", statusCode: null, reason: "network" };
  } finally {
    clearTimeout(timer);
    options.signal?.removeEventListener("abort", onAbort);
  }
}

export function publicApiFetch<T>(path: string, options?: ApiRequestOptions): Promise<ApiResult<T>> {
  return executeRequest<T>(path, options);
}

export async function authenticatedApiFetch<T>(path: string, options?: ApiRequestOptions): Promise<ApiResult<T>> {
  let sessionId: string | undefined;
  try {
    const cookieStore = await cookies();
    sessionId = cookieStore.get(sessionCookieName)?.value;
    const token = await authenticatedAccessToken(sessionId);
    if (!token) return { status: "unauthenticated", statusCode: 401 };
    return await executeRequest<T>(path, options, token, () => revokeSession(sessionId));
  } catch {
    // Session storage/renewal failures are operational failures, not invalid credentials.
    return { status: "error", statusCode: null, reason: "network" };
  }
}
