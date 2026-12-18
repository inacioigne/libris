import assert from "node:assert/strict";
import { test } from "node:test";
import { createRequire } from "node:module";

const load = createRequire(__filename);
const path = load.resolve("../lib/authorities/service");
const calls: unknown[] = [];
load.cache[path] = { exports: {
  searchAgents: async (params: unknown) => {
    calls.push(params);
    return { status: "unauthenticated", detail: "não transportar" };
  },
} } as NodeModule;
const actions: typeof import("../components/admin/cataloging/authorities/actions") =
  load("../components/admin/cataloging/authorities/actions");

test("ações validam antes da API e retornam apenas falhas públicas", async () => {
  for (const q of [" ", "A", "x".repeat(301)]) assert.equal((await actions.searchAuthorityAgents(q)).code, "validation_error");
  for (const ids of [[], ["legado"], Array(101).fill("x")]) assert.equal((await actions.resolveAuthorityAgents(ids)).code, "validation_error");
  for (const q of ["Machado", "INPA", "0000-0002-1825-0097"]) {
    const result = await actions.searchAuthorityAgents(" " + q + " ");
    assert.deepEqual(result, { code: "unauthenticated", error: "Sessão expirada. Entre novamente para continuar." });
    assert.deepEqual(calls.at(-1), { q, status: "active", limit: 15, offset: 0 });
  }
  assert.equal(calls.length, 3);
});
