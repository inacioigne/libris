import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { test } from "node:test";
import type { ApiResult } from "../lib/api/types";
import type { WorkspaceCreate } from "../lib/workspaces/types";

const load = createRequire(__filename);
const clientPath = load.resolve("../lib/api/client");
load(clientPath);
const client = load.cache[clientPath]!;
const original = client.exports;
const calls: unknown[][] = [];
let response: ApiResult<unknown>;
let batchResponses: ApiResult<unknown>[] = [];

// Load the service against a simulated authenticated client in this test process.
client.exports = { authenticatedApiFetch: async (...args: unknown[]) => {
  calls.push(args);
  return batchResponses.shift() ?? response;
} };
load("../lib/authorities/service");
const { createWorkspace, listWorkspaces, getWorkspaceSummary, updateWorkspace, validateWorkspace, publishWorkspace } = load("../lib/workspaces/service") as typeof import("../lib/workspaces/service");
const { resolveWorkspaceAgents } = load("../lib/workspaces/service") as typeof import("../lib/workspaces/service");
client.exports = original;

const path = "/bibliographic/workspaces";
const payload: WorkspaceCreate = {
  content: {},
  profiles: [{ entity_key: "$", profile_id: "obra", profile_version: "1.0" }],
};
const id = "e109d284-b417-43db-aa3f-a50202c932d2";
const created = { status: "ok", statusCode: 201, data: { id }, etag: '"1"', location: path + "/" + id } as const;

async function checkCreate(simulated: ApiResult<unknown>, expected: ApiResult<unknown>) {
  response = simulated;
  calls.length = 0;
  assert.deepEqual(await createWorkspace(payload), expected);
  assert.deepEqual(calls, [[path, { method: "POST", json: payload }]]);
}

test("cria uma única vez e preserva os metadados", async () => {
  await checkCreate(created, created);
});

test("rejeita corpo inválido ou sucesso com status inesperado", async () => {
  for (const data of [undefined, {}, { id: "inválido" }]) {
    await checkCreate({ ...created, data }, { status: "error", statusCode: 201, reason: "invalid_response" });
  }
  await checkCreate({ ...created, statusCode: 200 }, { status: "error", statusCode: 200, reason: "invalid_response" });
});

test("propaga falhas sem repetir o POST", async () => {
  for (const failure of [
    { status: "unauthenticated", statusCode: 401 },
    { status: "validation_error", statusCode: 422, detail: "Perfil inválido" },
    { status: "error", statusCode: null, reason: "timeout" },
  ] as const) await checkCreate(failure, failure);
});

test("preserva o contrato público da listagem", async () => {
  const query = { limit: 20, offset: 0 };
  const data = { items: [], total: 0, ...query };
  response = { ...created, statusCode: 200, data };
  calls.length = 0;
  assert.deepEqual(await listWorkspaces(query), { status: "ok", data });
  assert.deepEqual(calls, [[path, { query }]]);
});

test("resume todas as páginas sem contar publicadas novamente como validadas", async () => {
  const items = Array.from({ length: 100 }, () => ({ state: "open", valid: false }));
  batchResponses = [
    { ...created, statusCode: 200, data: { items, total: 102, limit: 100, offset: 0 } },
    { ...created, statusCode: 200, data: {
      items: [{ state: "open", valid: true }, { state: "published", valid: true }],
      total: 102, limit: 100, offset: 100,
    } },
  ];
  calls.length = 0;
  assert.deepEqual(await getWorkspaceSummary(), {
    status: "ok", data: { total: 102, open: 100, validated: 1, published: 1 },
  });
  assert.deepEqual(calls, [
    [path, { query: { limit: 100, offset: 0 } }],
    [path, { query: { limit: 100, offset: 100 } }],
  ]);
});

test("retorna resumo vazio para usuário sem catalogações", async () => {
  response = { ...created, statusCode: 200, data: { items: [], total: 0, limit: 100, offset: 0 } };
  assert.deepEqual(await getWorkspaceSummary(), {
    status: "ok", data: { total: 0, open: 0, validated: 0, published: 0 },
  });
});

test("não apresenta resumo parcial se uma página falhar ou a sessão expirar", async () => {
  for (const failure of [
    { status: "unauthenticated", statusCode: 401 },
    { status: "error", statusCode: null, reason: "network" },
  ] as const) {
    batchResponses = [
      { ...created, statusCode: 200, data: {
        items: Array.from({ length: 100 }, () => ({ state: "open", valid: false })),
        total: 101, limit: 100, offset: 0,
      } },
      failure,
    ];
    assert.deepEqual(await getWorkspaceSummary(), { status: failure.status });
  }
});

test("resolve referências de apresentação em lotes, deduplica por UUID e preserva ausências", async () => {
  const first = "e109d284-b417-43db-aa3f-a50202c932d2";
  const second = "550e8400-e29b-41d4-a716-446655440000";
  response = { status: "ok", statusCode: 200, etag: null, location: null, data: {
    items: [{ id: first, preferred_label: "Machado de Assis", class_uri: "urn:person", status: "inactive" }],
    missing_ids: [second],
  } };
  calls.length = 0;
  const mapped = await resolveWorkspaceAgents([first, second, first.toUpperCase(), "inválido"]);
  assert.equal(mapped.get(first)?.preferred_label, "Machado de Assis");
  assert.equal(mapped.get(first)?.status, "inactive");
  assert.equal(mapped.get(second)?.resolution, "missing");
  assert.equal(mapped.get("inválido")?.resolution, "invalid");
  assert.equal(calls.length, 1);
  assert.deepEqual((calls[0][1] as { json: { ids: string[] } }).json.ids, [first, second]);
});

test("divide resolução em consultas de no máximo 100 UUIDs e preserva falhas por lote", async () => {
  const ids = Array.from({ length: 205 }, (_, index) => `00000000-0000-4000-8000-${String(index).padStart(12, "0")}`);
  response = { status: "error", statusCode: null, reason: "network" };
  calls.length = 0;
  const mapped = await resolveWorkspaceAgents(ids);
  assert.deepEqual(calls.map(call => (call[1] as { json: { ids: string[] } }).json.ids.length), [100, 100, 5]);
  assert.equal(mapped.get(ids[0])?.resolution, "error");
  assert.equal(mapped.get(ids[204])?.resolution, "error");
});

test("mantém resoluções válidas quando outro lote falha e não consulta uma página sem agentes", async () => {
  const ids = Array.from({ length: 102 }, (_, index) =>
    `550e8400-e29b-41d4-a716-${String(index).padStart(12, "0")}`);
  calls.length = 0;
  assert.equal((await resolveWorkspaceAgents([])).size, 0);
  assert.equal(calls.length, 0);
  batchResponses = [
    { ...created, statusCode: 200, data: { items: [
      { id: ids[0], preferred_label: "Machado", class_uri: "urn:person", status: "active" },
      { id: ids[1], preferred_label: "Alencar", class_uri: "urn:person", status: "active" },
    ], missing_ids: ids.slice(2, 100) } },
    { ...created, statusCode: 200, data: undefined },
  ];
  const mapped = await resolveWorkspaceAgents([...ids, ids[1].toUpperCase(), ids[0]]);
  assert.deepEqual(ids.slice(0, 3).map(id => mapped.get(id)?.resolution), ["resolved", "resolved", "missing"]);
  assert.equal(mapped.get(ids[101])?.resolution, "error");
  assert.deepEqual(calls.map(call => (call[1] as { json: { ids: string[] } }).json.ids),
    [ids.slice(0, 100), ids.slice(100)]);
});

test("atualiza o conteúdo integral com If-Match e expõe validação e publicação", async () => {
  const content = { title: { main_title: "Dom Casmurro" }, contributions: [{ agent: id, roles: ["http://id.loc.gov/vocabulary/relators/aut"] }] };
  response = { status: "ok", statusCode: 204, data: undefined, etag: '"3"', location: null };
  calls.length = 0;
  assert.deepEqual(await updateWorkspace(id, 2, content), response);
  assert.deepEqual(calls, [[`/bibliographic/workspaces/${id}`, {
    method: "PUT", headers: { "If-Match": '"2"' }, json: content,
  }]]);

  const validation = { workspace_id: id, revision: 3, valid: false, errors: [{ code: "required", message: "Obrigatório", field: "/title/main_title" }], warnings: [] };
  response = { status: "ok", statusCode: 200, data: validation, etag: null, location: null };
  calls.length = 0;
  assert.deepEqual(await validateWorkspace(id), response);
  assert.deepEqual(calls, [[`/bibliographic/workspaces/${id}/validation`, { method: "POST" }]]);

  const publication = { workspace_id: id, revision: 3, state: "published", records: [] };
  response = { status: "ok", statusCode: 201, data: publication, etag: null, location: null };
  calls.length = 0;
  assert.deepEqual(await publishWorkspace(id), response);
  assert.deepEqual(calls, [[`/bibliographic/workspaces/${id}/publication`, { method: "POST" }]]);
});
