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

// Load the service against a simulated authenticated client in this test process.
client.exports = { authenticatedApiFetch: async (...args: unknown[]) => {
  calls.push(args);
  return response;
} };
const { createWorkspace, listWorkspaces } = load("../lib/workspaces/service") as typeof import("../lib/workspaces/service");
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
