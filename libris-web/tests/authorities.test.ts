import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { test } from "node:test";
import type { ApiRequestOptions, ApiResult } from "../lib/api/types";
import { getAgentErrorDetail, getAgentValidationIssues, isAgentErrorDetail } from "../lib/authorities/errors";
import type { AgentDocument, AgentSearchParams } from "../lib/authorities/types";

const load = createRequire(__filename);
const clientPath = load.resolve("../lib/api/client");
const original = load(clientPath);
const client = load.cache[clientPath]!;
const calls: [string, ApiRequestOptions][] = [];
let response: ApiResult<unknown>;

function loadService(): typeof import("../lib/authorities/service") {
  client.exports = { authenticatedApiFetch: async (url: string, options: ApiRequestOptions) => {
    calls.push([url, options]);
    return response;
  } };
  try {
    return load("../lib/authorities/service");
  } finally {
    client.exports = original;
  }
}
const { searchAgents, resolveAgents, getAgent, createAgent, updateAgent, matchAgents } = loadService();
const path = "/authorities/agents";
const ids = Array.from({ length: 101 }, (_, i) => `550e8400-e29b-41d4-a716-${String(i).padStart(12, "0")}`);
const [id, other, absent] = ids;
const profile = { profile_id: "agent-person", profile_version: "1.0.0" };
const org = { ...profile, profile_id: "agent-organization" };
const person = { id, preferred_label: "José Silva", class_uri: "urn:Person", status: "active" };
const institute = { id: other, preferred_label: "INPA", class_uri: "urn:Organization", status: "inactive" };
const data: AgentDocument = {
  preferred_label: person.preferred_label, sort_label: null, content: { birth_date: "1980" },
  labels: [{ label: "Silva, José", label_type: "variant", language: null }],
  identifiers: [{ scheme: "local", value: "123", uri: null }],
};
const empty = { preferred_label: "José", sort_label: null, content: {}, labels: [], identifiers: [] };
const etag = '"3"';
const { signal } = new AbortController();
const ok = (data: unknown) => ({ status: "ok", statusCode: 200, data, etag: null, location: null } as const);

async function check(run: () => Promise<ApiResult<unknown>>, result: ApiResult<unknown>,
  url: string, options: ApiRequestOptions) {
  response = result;
  calls.length = 0;
  const expected = structuredClone({ ...options, signal: undefined });
  assert.deepEqual(await run(), result);
  assert.equal(calls.length, 1);
  const [[actualUrl, actual]] = calls;
  assert.equal(actualUrl, url);
  assert.equal(actual.signal, options.signal);
  assert.equal(actual.method ?? "GET", options.method ?? "GET");
  assert.deepEqual(JSON.parse(JSON.stringify(actual)), JSON.parse(JSON.stringify(options)));
  assert.deepEqual({ ...options, signal: undefined }, expected);
}

test("pesquisa preserva filtros, paginação, ordem e evidências", async () => {
  const queries: AgentSearchParams[] = [
    { q: "José Silva", status: "active", class_uri: person.class_uri, profile_id: profile.profile_id, limit: 5, offset: 0 },
    { q: "INPA", status: "inactive", offset: 10 },
    { scheme: "orcid", identifier: "0000-0002-1825-0097", status: "all" },
  ];
  const items = [
    { ...institute, matched_label: "INPA", match_type: "alternative_label", matched_identifier: null },
    { ...person, matched_label: null, match_type: "identifier", matched_identifier: { scheme: "local", value: "123" } },
  ];
  for (const query of queries) {
    await check(() => searchAgents(query, { signal }), ok({ items, total: 2, limit: 5, offset: 0 }), path, { query, signal });
  }
  await check(() => searchAgents(), ok({ items: [], total: 0, limit: 20, offset: 0 }), path, { query: {} });
});

test("GET preserva documento, vínculo histórico ou nulo, timestamps e tag", async () => {
  for (const detail of [
    { ...person, ...profile, data }, { ...institute, ...org, data: { ...empty, preferred_label: "INPA" } },
    { ...person, profile_id: null, profile_version: null, data },
  ]) {
    const record = { ...detail, type: "agent", current_revision: 3,
      created_at: "2025-01-01T00:00:00Z", updated_at: "2026-01-01T00:00:00Z" };
    await check(() => getAgent(detail.id, { signal }), { ...ok(record), etag }, path + "/" + detail.id, { signal });
  }
  await check(() => getAgent(absent), { status: "not_found", statusCode: 404 }, path + "/" + absent, {});
});

test("UUID inválido não gera GET nem PUT", async () => {
  calls.length = 0;
  for (const bad of ["", "../admin", id + "?x", "abc"]) {
    assert.equal((await getAgent(bad)).status, "not_found");
    assert.equal((await updateAgent(bad, { ...profile, data }, etag)).status, "not_found");
  }
  assert.equal(calls.length, 0);
});

test("resolve uma vez por lote, sem truncar nem confundir inativos e ausentes", async () => {
  for (const batch of [[], [id], [other, absent, id, other], ids.slice(0, 100), ids]) {
    const items = [...new Set(batch)].filter(key => key !== absent)
      .map(key => key === other ? institute : { ...person, id: key });
    const result = batch.length > 100 ? { status: "validation_error", statusCode: 422 } as const
      : ok({ items, missing_ids: batch.includes(absent) ? [absent] : [] });
    await check(() => resolveAgents(Object.freeze(batch), { signal }), result, path + "/resolve",
      { method: "POST", json: { ids: [...batch] }, signal });
  }
});

test("criação mínima, completa e organização sem enriquecimento ou consulta extra", async () => {
  for (const payload of [
    { ...profile, data: { preferred_label: "José Silva" } },
    { ...profile, data: { ...data, labels: [{ ...data.labels[0], label_type: "variant" as const }] } },
    { ...org, data: { preferred_label: "INPA" } },
  ]) {
    const ref = payload.profile_id === org.profile_id ? institute : person;
    await check(() => createAgent(payload), {
      ...ok({ ...ref, type: "agent", current_revision: 1 }), statusCode: 201, etag: '"1"', location: path + "/" + ref.id,
    }, path, { method: "POST", json: payload });
  }
});

test("PUT integral mantém aspas e aceita limpeza explícita, sem GET ou retry", async () => {
  for (const document of [data, empty]) {
    const json = { ...profile, data: document };
    await check(() => updateAgent(id, json, etag), { ...ok(undefined), statusCode: 204 },
      path + "/" + id, { method: "PUT", headers: { "If-Match": etag }, json });
  }
});

test("matches consultivo não converte conflito em falha HTTP", async () => {
  const json = { ...profile, exclude_id: id, limit: 10, data: { labels: [{ label: "José" }], identifiers: [{ scheme: "local" }] } };
  for (const levels of [[], ["conflict", "high", "possible"]]) {
    const items = levels.map(level => ({ ...person, level, blocking: level === "conflict",
      reasons: [{ code: "exact_variant_label", message: "Variante" }] }));
    const found = items.length > 0;
    await check(() => matchAgents(json, { signal }), ok({ items, has_conflicts: found, has_more: found, has_matches: found }),
      path + "/matches", { method: "POST", json, signal });
  }
});

test("preserva falhas de escrita sem retry e interpreta apenas detalhes válidos", async () => {
  const issues = [{ code: "required", message: "Obrigatório", field: "/data/identifiers/1/value" }];
  const detail = { code: "authority_validation_error", message: "Inválido", issues };
  const json = { ...profile, data: empty };
  const failures: ApiResult<never>[] = [
    { status: "unauthenticated", statusCode: 401 }, { status: "forbidden", statusCode: 403 },
    { status: "not_found", statusCode: 404 },
    { status: "conflict", statusCode: 409, detail: { code: "identifier_already_in_use", message: "Conflito" } },
    { status: "validation_error", statusCode: 422, detail },
    { status: "precondition_failed", statusCode: 412 }, { status: "precondition_required", statusCode: 428 },
    { status: "error", reason: "http", statusCode: 400, detail: { code: "invalid_if_match", message: "Tag inválida" } },
    { status: "error", reason: "http", statusCode: 500 }, { status: "error", reason: "http", statusCode: 503 },
    { status: "error", reason: "invalid_response", statusCode: 200 },
    { status: "error", reason: "timeout", statusCode: null }, { status: "error", reason: "network", statusCode: null },
    { status: "error", reason: "aborted", statusCode: null },
  ];
  for (const failure of failures) {
    const tag = failure.statusCode === 400 ? "3" : etag;
    await check(() => updateAgent(id, json, tag), failure, path + "/" + id,
      { method: "PUT", headers: { "If-Match": tag }, json });
    if (![400, 412, 428].includes(failure.statusCode ?? 0)) {
      await check(() => createAgent(json), failure, path, { method: "POST", json });
    }
    assert.deepEqual(getAgentValidationIssues(failure), failure.statusCode === 422 ? issues : []);
  }
  assert.deepEqual(getAgentErrorDetail({ status: "validation_error", statusCode: 422, detail }), detail);
  assert.ok(isAgentErrorDetail({ ...detail, issues: null }));
  for (const value of [undefined, null, "texto", [{ type: "missing", loc: ["body"], msg: "x" }],
    { detail }, { ...detail, issues: [{}] }, { ...detail, issues: "x" }, { ...detail, code: 1 }]) {
    assert.equal(isAgentErrorDetail(value), false);
  }
});
