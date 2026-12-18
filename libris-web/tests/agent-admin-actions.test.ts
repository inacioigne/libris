import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { test } from "node:test";
import { adminAgentRequest, agentIssueField } from "../lib/authorities/admin-serialization";
import { defaults } from "../lib/forms/serialization";
import type { AgentDetail, AgentMatchRequest, AgentMatchResult, AgentUpdateRequest } from "../lib/authorities/types";
import type { ApiFailure } from "../lib/api/types";

const load = createRequire(__filename);
function stub(path: string, exports: unknown) {
  const filename = load.resolve(path);
  load.cache[filename] = { filename, loaded: true, exports } as NodeModule;
}
stub("server-only", {});
const definitions = "../../libris-api/cataloging_profiles/agent/";
const schemas: string[] = [];
stub("../lib/templates/service", {
  getTemplate: async (id: string, version: string) => {
    schemas.push(id + "/" + version);
    return { status: "ok", data: load(definitions + `templates/${id}/${version}.json`) };
  },
});
stub("../lib/profiles/service", {
  getProfileVersion: async (id: string, version: string) => {
    schemas.push(id + "/" + version);
    return { status: "ok", data: load(definitions + `profiles/${id}/${version}.json`) };
  },
});
const id = "550e8400-e29b-41d4-a716-446655440000";
const agent: AgentDetail = {
  id, type: "agent", profile_id: "agent-person", profile_version: "1.0.0",
  class_uri: "http://id.loc.gov/ontologies/bibframe/Person", status: "active", current_revision: 3,
  data: { preferred_label: "Camila", sort_label: "Camila", content: { given_name: "Camila", hidden: { value: "preservar" } },
    labels: [{ label: "Cami", label_type: "variant", language: null }],
    identifiers: [{ scheme: "viaf", value: "1", uri: null }] },
  created_at: "2025-01-01T00:00:00Z", updated_at: "2025-01-01T00:00:00Z",
};
let writeError: ApiFailure | undefined;
let etag = '"3"';
let matches: AgentMatchResult;
const calls: unknown[] = [];
stub("next/cache", { revalidatePath: () => undefined });
stub("../lib/authorities/service", {
  getAgent: async (id: string) => { calls.push(["get", id]); return { status: "ok", data: agent, etag }; },
  matchAgents: async (request: AgentMatchRequest) => { calls.push(["match", request]); return { status: "ok", data: matches }; },
  createAgent: async (request: AgentUpdateRequest) => { calls.push(["post", request]); return writeError ?? { status: "ok", data: { id } }; },
  updateAgent: async (id: string, request: AgentUpdateRequest, tag: string) => {
    calls.push(["put", id, request, tag]);
    return writeError ?? { status: "ok", statusCode: 204 };
  },
});
const { loadAgentForm }: typeof import("../lib/authorities/admin-forms") = load("../lib/authorities/admin-forms");
const { saveAdminAgent }: typeof import("../app/admin/authority/actions") = load("../app/admin/authority/actions");

test("templates completos, serialização integral e operações administrativas versionadas", async () => {
  const person = await loadAgentForm("agent-person", "1.0.0");
  const organization = await loadAgentForm("agent-organization", "1.0.0");
  assert.ok(person.form && organization.form);
  assert.deepEqual(schemas, ["person-default/1.0.0", "agent-person/1.0.0", "organization-default/1.0.0", "agent-organization/1.0.0"]);
  assert.equal((await loadAgentForm("agent-person", "2.0.0")).code, "unavailable");

  const values = defaults(person.form, agent.data);
  assert.deepEqual(adminAgentRequest(person.form, values, agent.data).data, agent.data);
  const request = adminAgentRequest(person.form, { ...values, sort_label: "", labels: [], identifiers: [] });
  assert.deepEqual(request, { profile_id: "agent-person", profile_version: "1.0.0",
    data: { ...agent.data, sort_label: null, labels: [], identifiers: [] } });
  const organizationRequest = adminAgentRequest(organization.form, {
    ...defaults(organization.form), preferred_label: "Instituto",
    labels: [{ label: "INST", label_type: "abbreviated" }, { label: "Instituto de Pesquisa", label_type: "variant" }],
    identifiers: [{ scheme: "ror", value: "https://ror.org/03yrm5c26", uri: "" }, { scheme: "viaf", value: "12" }],
  });
  assert.equal(organizationRequest.data.labels.length, 2);
  assert.equal(organizationRequest.data.identifiers.length, 2);
  assert.deepEqual(organizationRequest.data.content, {});
  assert.equal(agentIssueField("/data/identifiers/0/value", person.form), "identifiers.0.value");

  const candidate = { id, class_uri: agent.class_uri, status: "active", preferred_label: "Camila",
    level: "high" as const, blocking: false, reasons: [{ code: "name", message: "Nome igual" }] };
  matches = { has_conflicts: true, has_matches: false, has_more: true, items: [] };
  const blocked = await saveAdminAgent(request);
  assert.ok(blocked.review);
  await saveAdminAgent(request, undefined, blocked.token);
  assert.equal(calls.some(call => Array.isArray(call) && call[0] === "post"), false);
  matches = { has_conflicts: false, has_matches: true, has_more: false, items: [candidate] };
  const check = await saveAdminAgent(request);
  assert.ok(check.review && check.token);
  const changed = { ...request, data: { ...request.data, preferred_label: "Camila A." } };
  assert.ok((await saveAdminAgent(changed, undefined, check.token)).review);
  assert.equal((await saveAdminAgent(request, undefined, check.token)).id, id);

  matches = { has_conflicts: false, has_matches: false, has_more: false, items: [] };
  assert.equal((await saveAdminAgent(organizationRequest)).id, id);
  const target = { id, etag };
  calls.length = 0;
  assert.deepEqual(await saveAdminAgent(request, target), { id, refreshed: true });
  assert.deepEqual(calls, [["get", id], ["match", { ...request, exclude_id: id }], ["put", id, request, '"3"'], ["get", id]]);

  for (const failure of [
    { status: "conflict", statusCode: 409, detail: { code: "identifier", message: "Identificador em uso." } },
    { status: "precondition_failed", statusCode: 412 },
    { status: "validation_error", statusCode: 422, detail: { code: "data", message: "Inválido", issues: [
      { code: "format", field: "/data/identifiers/0/value", message: "Formato inválido" },
    ] } },
    { status: "precondition_required", statusCode: 428 },
  ] as const) {
    writeError = failure;
    const rejected = await saveAdminAgent(request, target);
    assert.equal(rejected.code, failure.status);
    if (failure.status === "conflict") assert.equal(rejected.error, "Identificador em uso.");
    if (failure.status === "validation_error") assert.equal(rejected.issues?.[0].field, "/data/identifiers/0/value");
  }
  writeError = undefined;
  assert.equal((await saveAdminAgent(request, { id, etag: "" })).code, "precondition_required");
  etag = '"4"';
  assert.equal((await saveAdminAgent(request, target)).code, "precondition_failed");
  agent.status = "inactive";
  assert.equal((await saveAdminAgent(request, { id, etag })).code, "conflict");
  agent.status = "active";
  agent.profile_id = null;
  assert.equal((await saveAdminAgent(request, { id, etag })).code, "conflict");
});
