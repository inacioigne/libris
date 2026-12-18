import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { test } from "node:test";
import { quickAgentRequest } from "../lib/authorities/quick-create";

const load = createRequire(__filename);
function stub(path: string, exports: unknown) {
  const filename = load.resolve(path);
  load.cache[filename] = { filename, loaded: true, exports } as NodeModule;
}
const definitions = "../../libris-api/cataloging_profiles/agent/";
const calls: string[][] = [];
stub("../lib/templates/service", {
  getTemplate: async (id: string) => {
    calls.push(["template", id]);
    return { status: "ok", data: load(definitions + `templates/${id}/1.0.0.json`) };
  },
});
stub("../lib/profiles/service", {
  getProfileVersion: async (id: string, version: string) => {
    calls.push(["profile", id, version]);
    return { status: "ok", data: load(definitions + `profiles/${id}/${version}.json`) };
  },
});
const writes: unknown[] = [];
stub("../lib/authorities/service", {
  matchAgents: async (payload: unknown) => {
    writes.push(payload);
    return { status: "ok", data: { items: [], has_matches: false, has_conflicts: false, has_more: false } };
  },
  createAgent: async (payload: unknown) => {
    writes.push(payload);
    return { status: "conflict", detail: { code: "identifier_already_in_use", message: "Identificador em uso." } };
  },
});
const actions: typeof import("../components/admin/cataloging/authorities/quick-create-actions") =
  load("../components/admin/cataloging/authorities/quick-create-actions");

test("ações carregam a versão referenciada e usam os contratos de match e criação", async () => {
  assert.ok("error" in await actions.loadQuickAgentForm("outro"));
  assert.deepEqual(calls, []);
  const person = await actions.loadQuickAgentForm("person");
  const organization = await actions.loadQuickAgentForm("organization");
  assert.ok("data" in person && person.data);
  assert.ok("data" in organization && organization.data);
  assert.deepEqual(calls, [
    ["template", "person-quick"], ["profile", "agent-person", "1.0.0"],
    ["template", "organization-quick"], ["profile", "agent-organization", "1.0.0"],
  ]);
  const payload = quickAgentRequest(person.data, {
    preferred_label: "Machado",
    content: { birth_date: "1839", death_date: "" },
    identifiers: [{ scheme: "viaf", value: "123", uri: "" }],
  });
  assert.deepEqual(payload, {
    profile_id: "agent-person", profile_version: "1.0.0",
    data: { preferred_label: "Machado", content: { birth_date: "1839" }, identifiers: [{ scheme: "viaf", value: "123" }] },
  });
  assert.ok("error" in await actions.matchQuickAgent({ ...payload, profile_id: "work" }));
  assert.deepEqual(writes, []);
  assert.ok("data" in await actions.matchQuickAgent(payload));
  assert.deepEqual(await actions.createQuickAgent(payload), { code: "conflict", error: "Identificador em uso.", issues: [] });
  assert.deepEqual(writes, [payload, payload]);
});

test("a serialização compartilhada remove wrappers e preserva zero e false", async () => {
  const person = await actions.loadQuickAgentForm("person");
  assert.ok("data" in person && person.data);
  const form = structuredClone(person.data);
  form.sections[0].fields.push({
    path: "/content/repeated", label: "Teste", component: "number", value_type: "literal",
    required: false, repeatable: true,
  });
  const payload = quickAgentRequest(form, {
    preferred_label: "Machado", content: { repeated: [{ value: 0 }, { value: false }] },
  });
  assert.deepEqual(payload.data.content, { repeated: [0, false] });
});
