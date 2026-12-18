import assert from "node:assert/strict";
import { afterEach, test } from "node:test";
import { publicApiFetch } from "../lib/api/client";

const originalFetch = globalThis.fetch;
const originalApiUrl = process.env.LIBRIS_API_URL;

afterEach(() => {
  globalThis.fetch = originalFetch;
  if (originalApiUrl === undefined) delete process.env.LIBRIS_API_URL;
  else process.env.LIBRIS_API_URL = originalApiUrl;
});

test("constrói URL com consulta codificada, preservando zero e booleanos", async () => {
  process.env.LIBRIS_API_URL = "http://localhost:8000";
  let requestedUrl = "";
  globalThis.fetch = async (input) => {
    requestedUrl = String(input);
    return Response.json({ items: [] });
  };
  const result = await publicApiFetch<{ items: unknown[] }>("/works", {
    query: { q: "José de Alencar", limit: 0, include: false, ignored: null, absent: undefined },
  });
  assert.equal(result.status, "ok");
  const url = new URL(requestedUrl);
  assert.equal(url.origin, "http://localhost:8000");
  assert.equal(url.searchParams.get("q"), "José de Alencar");
  assert.equal(url.searchParams.get("limit"), "0");
  assert.equal(url.searchParams.get("include"), "false");
  assert.equal(url.searchParams.has("ignored"), false);
  assert.equal(url.searchParams.has("absent"), false);
});

test("requisição pública não encaminha credenciais e envia cabeçalhos adicionais", async () => {
  let captured: RequestInit | undefined;
  globalThis.fetch = async (_input, init) => {
    captured = init;
    return Response.json({ ok: true });
  };
  await publicApiFetch("/works", { headers: { "If-None-Match": '"v1"' } });
  const headers = new Headers(captured?.headers);
  assert.equal(headers.get("Accept"), "application/json");
  assert.equal(headers.get("If-None-Match"), '"v1"');
  assert.equal(headers.has("Authorization"), false);
  assert.equal(headers.has("Cookie"), false);
  assert.equal(captured?.cache, "no-store");
  assert.equal(captured?.redirect, "error");
});

test("serializa JSON e suporta métodos HTTP sem repetir requisições", async () => {
  for (const method of ["POST", "PUT", "PATCH", "DELETE"] as const) {
    let captured: RequestInit | undefined;
    globalThis.fetch = async (_input, init) => {
      captured = init;
      return new Response(null, { status: 204, headers: { ETag: '"2"' } });
    };
    const result = await publicApiFetch<void>("/bibliographic/workspaces/1", {
      method,
      json: { title: "Obra" },
      headers: { "If-Match": '"1"' },
    });
    assert.equal(result.status, "ok");
    if (result.status === "ok") {
      assert.equal(result.data, undefined);
      assert.equal(result.etag, '"2"');
    }
    assert.equal(captured?.method, method);
    assert.equal(captured?.body, JSON.stringify({ title: "Obra" }));
    assert.equal(new Headers(captured?.headers).get("If-Match"), '"1"');
  }
});

test("rejeita caminhos externos, Authorization arbitrário e corpo GET antes do fetch", async () => {
  let calls = 0;
  globalThis.fetch = async () => { calls += 1; return Response.json({}); };
  const external = await publicApiFetch("https://attacker.example/collect");
  const auth = await publicApiFetch("/works", { headers: { Authorization: "Bearer forged" } });
  const getBody = await publicApiFetch("/works", { json: {} });
  for (const result of [external, auth, getBody]) {
    assert.equal(result.status, "error");
    if (result.status === "error") assert.equal(result.reason, "configuration");
  }
  assert.equal(calls, 0);
});

test("preserva metadados e classifica respostas HTTP e JSON inválido", async () => {
  globalThis.fetch = async () => new Response(JSON.stringify({ id: "abc" }), {
    status: 201,
    headers: { ETag: '"1"', Location: "/bibliographic/workspaces/abc" },
  });
  const created = await publicApiFetch<{ id: string }>("/bibliographic/workspaces");
  assert.equal(created.status, "ok");
  if (created.status === "ok") {
    assert.equal(created.etag, '"1"');
    assert.equal(created.location, "/bibliographic/workspaces/abc");
  }

  const statuses = [
    [404, "not_found"], [409, "conflict"], [412, "precondition_failed"],
    [422, "validation_error"], [428, "precondition_required"], [500, "error"],
  ] as const;
  for (const [status, expected] of statuses) {
    globalThis.fetch = async () => new Response(status === 422
      ? JSON.stringify({ detail: [{ type: "missing", loc: ["body", "profiles"], msg: "Field required", input: "secret" }] })
      : "not-json", { status });
    const result = await publicApiFetch("/works");
    assert.equal(result.status, expected);
    if (status === 422 && result.status === "validation_error") {
      assert.deepEqual(result.detail, [{ type: "missing", loc: ["body", "profiles"], msg: "Field required" }]);
    }
    if (status === 500 && result.status === "error") assert.equal(result.statusCode, 500);
  }

  globalThis.fetch = async () => new Response("{", { status: 200 });
  const invalid = await publicApiFetch("/works");
  assert.equal(invalid.status, "error");
  if (invalid.status === "error") assert.equal(invalid.reason, "invalid_response");
});

test("distingue falha de rede, timeout e cancelamento explícito", async () => {
  globalThis.fetch = async () => { throw new TypeError("connection failed"); };
  const network = await publicApiFetch("/works");
  assert.equal(network.status, "error");
  if (network.status === "error") assert.equal(network.reason, "network");

  globalThis.fetch = (_input, init) => new Promise((_resolve, reject) => {
    init?.signal?.addEventListener("abort", () => reject(new DOMException("aborted", "AbortError")), { once: true });
  });
  const timeout = await publicApiFetch("/works", { timeoutMs: 5 });
  assert.equal(timeout.status, "error");
  if (timeout.status === "error") assert.equal(timeout.reason, "timeout");

  const controller = new AbortController();
  controller.abort();
  const aborted = await publicApiFetch("/works", { signal: controller.signal });
  assert.equal(aborted.status, "error");
  if (aborted.status === "error") assert.equal(aborted.reason, "aborted");
});

test("sanitiza erros de domínio inclusive em 400, sem perder JSON Pointer", async () => {
  const hidden = Object.fromEntries(["input", "ctx", "token", "access_token", "refresh_token",
    "authorization", "password", "traceback", "stack", "SQL"].map(key => [key, "secret"]));
  const issue = { code: "required", field: "/data/preferred_label", message: "Campo obrigatório." };
  const detail = { code: "authority_validation_error", message: "Dados do agente inválidos." };
  for (const status of [400, 409, 412, 422, 428]) {
    globalThis.fetch = async () => Response.json({
      ...hidden, detail: { ...hidden, ...detail, issues: [{ ...hidden, ...issue }] },
    }, { status });
    const result = await publicApiFetch("/works");
    assert.ok("detail" in result);
    assert.deepEqual(result.detail, { ...detail, issues: [issue] });
    if (status === 400) {
      assert.equal(result.status, "error");
      assert.equal(result.reason, "http");
      assert.equal(result.statusCode, 400);
    }
  }
});

test("mantém limites de strings, listas e profundidade nos detalhes", async () => {
  const issue = { code: "x", message: "a".repeat(1001), field: "/data/labels/0/label" };
  globalThis.fetch = async () => Response.json({ detail: {
    issues: Array(51).fill(issue), detail: { detail: { detail: { detail: { message: "deep" } } } },
  } }, { status: 422 });
  const result = await publicApiFetch("/works");
  assert.equal(result.status, "validation_error");
  assert.deepEqual(result.detail, {
    issues: Array(50).fill({ ...issue, message: "a".repeat(1000) }),
    detail: { detail: { detail: { detail: { message: undefined } } } },
  });
});

test("204 sem representação nem nova tag", async () => {
  globalThis.fetch = async () => new Response(null, { status: 204 });
  assert.deepEqual(await publicApiFetch<void>("/works", { method: "PUT" }), {
    status: "ok", statusCode: 204, data: undefined, etag: null, location: null,
  });
});
