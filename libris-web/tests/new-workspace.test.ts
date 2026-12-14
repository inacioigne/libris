import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { test } from "node:test";

const load = createRequire(__filename);
// Use the navigation entry that Next resolves for Server Components.
const navigation = load.resolve("next/dist/api/navigation.react-server");
load(navigation);
load.cache[load.resolve("next/navigation")] = load.cache[navigation];
const calls: unknown[] = [];
let status = "ok";
const profile = { entity_type: "work", id: "obra", recommended_version: "1.0" };
for (const [path, replacement] of [
  ["../lib/cataloging-profiles/service", { listCatalogingProfiles: async (filter: unknown) => {
    assert.deepEqual(filter, { entityType: "work" });
    return { status: "ok", data: { items: [profile] } };
  } }],
  ["../lib/workspaces/service", { createWorkspace: async (payload: unknown) => {
    calls.push(payload);
    return { status, data: { id: "e109d284-b417-43db-aa3f-a50202c932d2" } };
  } }],
] as const) {
  load(path);
  load.cache[load.resolve(path)]!.exports = replacement;
}
const { createWorkspaceAction } = load("../app/admin/workspaces/new/actions") as typeof import("../app/admin/workspaces/new/actions");

function submit(id: string, version: string) {
  calls.length = 0;
  const form = new FormData();
  if (id) form.set("profile_id", id);
  if (version) form.set("profile_version", version);
  return createWorkspaceAction({ message: "" }, form);
}

test("rejeita seleção ausente, adulterada ou desatualizada antes da criação", async () => {
  for (const [id, version] of [["", "1.0"], ["obra", ""], ["outra", "1.0"], ["obra", "0.9"]]) {
    assert.equal((await submit(id, version)).recovery, "refresh");
    assert.equal(calls.length, 0);
  }
});

test("cria uma vez e redireciona ao editor do rascunho criado", async () => {
  status = "ok";
  await assert.rejects(submit("obra", "1.0"), { digest: /;\/admin\/workspaces\/e109d284-b417-43db-aa3f-a50202c932d2\/edit;/ });
  assert.deepEqual(calls, [{ content: {}, profiles: [{ entity_key: "$", profile_id: "obra", profile_version: "1.0" }] }]);
});

test("sessão expirada retorna ao formulário após login", async () => {
  status = "unauthenticated";
  await assert.rejects(submit("obra", "1.0"), { digest: /;\/api\/auth\/login\?returnTo=%2Fadmin%2Fworkspaces%2Fnew;/ });
  assert.equal(calls.length, 1);
});

test("distingue rejeição de perfil e criação não confirmada sem repetir", async () => {
  for (const [failure, recovery] of [["validation_error", "refresh"], ["error", "check"]]) {
    status = failure;
    assert.equal((await submit("obra", "1.0")).recovery, recovery);
    assert.equal(calls.length, 1);
  }
});
