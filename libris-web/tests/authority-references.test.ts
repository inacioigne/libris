import assert from "node:assert/strict";
import { test } from "node:test";
import { collectAuthorityReferences } from "../lib/authorities/references";
import type { ResolvedForm } from "../lib/templates/resolve";

test("percorre recursos, grupos e binds escapados sem coletar valores alheios", () => {
  const id = "550e8400-e29b-41d4-a716-446655440000";
  const form = { sections: [{ fields: [{ path: "/obj", fields: [{
    path: "/obj/rows", fields: [
      { path: "/obj/rows/a~1b", lookup: { kind: "authority", id: "agent" } },
      { path: "/obj/rows/role", lookup: { kind: "vocabulary", id: "roles" } },
    ],
  }] }] }] } as ResolvedForm;
  assert.deepEqual(collectAuthorityReferences(form, {}), []);
  assert.deepEqual(collectAuthorityReferences(form, { obj: { rows: [
    { "a/b": [id, "", "legado"], role: id.replace(/0$/, "1") }, { "a/b": id.toUpperCase() },
  ] } }), [id]);
});

test("coleta agentes em contribuições repetíveis por lookup resolvido", () => {
  const id = "550e8400-e29b-41d4-a716-446655440000";
  const form = { sections: [{ fields: [{ path: "/contributions", fields: [
    { path: "/contributions/agent", lookup: { kind: "authority", id: "agent" } },
    { path: "/contributions/roles", lookup: { kind: "vocabulary", id: "loc-relators" } },
  ] }] }] } as ResolvedForm;
  assert.deepEqual(collectAuthorityReferences(form, { contributions: [
    { agent: id, roles: [id] }, { agent: id.toUpperCase(), roles: [] },
  ] }), [id]);
});
