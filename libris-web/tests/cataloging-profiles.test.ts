import assert from "node:assert/strict";
import { afterEach, test } from "node:test";
import { listCatalogingProfiles, getCatalogingProfileVersion } from "../lib/cataloging-profiles/service";

const originalFetch = globalThis.fetch;
afterEach(() => { globalThis.fetch = originalFetch; });

function respond(data: unknown, status = 200) {
  const paths: string[] = [];
  globalThis.fetch = async (input, init) => {
    const url = new URL(String(input));
    paths.push(url.pathname + url.search);
    const headers = new Headers(init?.headers);
    assert.equal(headers.has("Authorization"), false);
    assert.equal(headers.has("Cookie"), false);
    assert.equal(init?.method, "GET");
    return Response.json(data, { status, headers: { ETag: '"v1"', Location: "/perfil" } });
  };
  return paths;
}

function success(data: unknown) {
  return { status: "ok", statusCode: 200, etag: '"v1"', location: "/perfil", data };
}

test("lista vazia e filtro opcional preservam resposta e metadados", async () => {
  const empty = respond({ items: [] });
  assert.deepEqual(await listCatalogingProfiles(), success({ items: [] }));
  assert.deepEqual(empty, ["/cataloging-profiles"]);
  const data = { items: ["z", "a"].map(id => ({
    id, label: "Obra " + id, entity_type: "work", recommended_version: "2.0",
  })) };
  const filtered = respond(data);
  assert.deepEqual(await listCatalogingProfiles({ entityType: "work" }), success(data));
  assert.deepEqual(filtered, ["/cataloging-profiles?entity_type=work"]);
});

test("rejeita listas e definições malformadas", async () => {
  const invalid = { status: "error", statusCode: 200, reason: "invalid_response" };
  for (const data of [{}, { items: [{}] }]) {
    respond(data);
    assert.deepEqual(await listCatalogingProfiles(), invalid);
  }
  respond({ id: "x", version: "1", entity_type: "work", label: "Obra", sections: {} });
  assert.deepEqual(await getCatalogingProfileVersion("x", "1"), invalid);
});

test("consulta a versão exata e preserva regras e vocabulários", async () => {
  const data = { id: "obra/a", version: "1 #", entity_type: "work", label: "Obra",
    sections: [{ fields: [{ vocabulary: "loc-languages" }] }], rules: { publish: ["title"] } };
  const paths = respond(data);
  assert.deepEqual(await getCatalogingProfileVersion(data.id, data.version), success(data));
  assert.deepEqual(paths, ["/cataloging-profiles/obra%2Fa/versions/1%20%23"]);
});

test("segmentos inválidos não geram requisição e 404 não gera fallback", async () => {
  const paths = respond({}, 404);
  for (const [id, version] of [[" ", "1"], ["a", ".."], ["a", "\ud800"]]) {
    assert.deepEqual(await getCatalogingProfileVersion(id, version),
      { status: "error", statusCode: null, reason: "configuration" });
  }
  assert.deepEqual(await getCatalogingProfileVersion("a", "1"), { status: "not_found", statusCode: 404 });
  assert.deepEqual(paths, ["/cataloging-profiles/a/versions/1"]);
});

test("propaga falha de comunicação nas duas operações", async () => {
  globalThis.fetch = async () => { throw new TypeError("offline"); };
  const network = { status: "error", statusCode: null, reason: "network" };
  assert.deepEqual(await listCatalogingProfiles(), network);
  assert.deepEqual(await getCatalogingProfileVersion("a", "1"), network);
});
