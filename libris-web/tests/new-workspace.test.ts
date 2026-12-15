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
load("../lib/workspaces/service");
load.cache[load.resolve("../lib/workspaces/service")]!.exports = { createWorkspaceFromTemplate: async (id: string) => {
  calls.push(id);
  return { status, data: { id: "e109d284-b417-43db-aa3f-a50202c932d2" } };
} };
const { createWorkspaceAction } = load("../app/admin/workspaces/new/actions") as typeof import("../app/admin/workspaces/new/actions");

function submit(id: string) {
  calls.length = 0;
  const form = new FormData();
  if (id) form.set("template_id", id);
  return createWorkspaceAction({ message: "" }, form);
}

test("rejeita seleção ausente antes da criação", async () => {
  assert.equal((await submit("")).recovery, "refresh");
  assert.equal(calls.length, 0);
});

test("cria uma vez e redireciona ao editor do rascunho criado", async () => {
  status = "ok";
  await assert.rejects(submit("monograph"), { digest: /;\/admin\/workspaces\/e109d284-b417-43db-aa3f-a50202c932d2\/edit;/ });
  assert.deepEqual(calls, ["monograph"]);
});

test("sessão expirada retorna ao formulário após login", async () => {
  status = "unauthenticated";
  await assert.rejects(submit("monograph"), { digest: /;\/api\/auth\/login\?returnTo=%2Fadmin%2Fworkspaces%2Fnew;/ });
  assert.equal(calls.length, 1);
});

test("distingue template inexistente e criação não confirmada sem repetir", async () => {
  for (const [failure, recovery] of [["not_found", "refresh"], ["error", "check"]]) {
    status = failure;
    assert.equal((await submit("monograph")).recovery, recovery);
    assert.equal(calls.length, 1);
  }
});
