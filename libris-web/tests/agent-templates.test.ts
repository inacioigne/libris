import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { test } from "node:test";
import type { Profile } from "../lib/profiles/types";
import type { Template } from "../lib/templates/types";
import { resolveTemplate } from "../lib/templates/resolve";

const base = new URL("../../libris-api/cataloging_profiles/agent/", import.meta.url);
async function definition<T>(kind: "profiles" | "templates", id: string): Promise<T> {
  return JSON.parse(await readFile(new URL(`${kind}/${id}/1.0.0.json`, base), "utf8")) as T;
}

test("os templates de agentes resolvem binds, cardinalidade e opções dos JSON reais", async () => {
  for (const [templateId, profileId] of [
    ["person-default", "agent-person"], ["person-quick", "agent-person"],
    ["organization-default", "agent-organization"], ["organization-quick", "agent-organization"],
  ]) {
    const [template, profile] = await Promise.all([
      definition<Template>("templates", templateId), definition<Profile>("profiles", profileId),
    ]);
    const resolved = resolveTemplate(template, profile);
    const fields = resolved.sections.flatMap(section => section.fields);
    assert.ok(fields.some(field => field.path === "/preferred_label" && field.required));
    const grouped = fields.flatMap(field => field.fields ?? []);
    for (const group of fields.filter(field => field.component === "group")) {
      assert.equal(group.repeatable, true);
      assert.ok(group.fields?.every(child => child.path.startsWith(group.path + "/")));
    }
    if (templateId === "person-quick") assert.ok(fields.some(field => field.path === "/content/birth_date"));
    else if (profileId === "agent-person") assert.ok(fields.some(field => field.path === "/content/given_name"));
    else assert.ok(fields.some(field => field.path === "/content/foundation_date") || templateId === "organization-quick");
    const selects = [...fields, ...grouped].filter(field => field.component === "select");
    for (const select of selects) assert.ok(select.options?.length);
    assert.ok(fields.every(field => field.component === "group" || !["content"].includes(field.path.slice(1))));
  }
});
