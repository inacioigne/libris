import assert from "node:assert/strict";
import test from "node:test";
import { resolveTemplate, type ResolvedField, type ResolvedForm } from "@/lib/templates/resolve";
import type { Profile } from "@/lib/profiles/types";
import type { Template } from "@/lib/templates/types";
import { buildDefaultValues } from "@/lib/forms/buildDefaultValues";
import { emptyRow } from "@/lib/forms/emptyRow";
import { defaults, serialized } from "@/lib/forms/serialization";

const field = (overrides: Partial<ResolvedField>): ResolvedField => ({
  path: "/items", label: "Itens", component: "group", value_type: "resource", required: false,
  repeatable: true, fields: [], ...overrides,
});
const form = (...fields: ResolvedField[]): ResolvedForm => ({
  id: "test", version: "1", profile_id: "profile", profile_version: "1",
  sections: [{ id: "main", label: "Principal", order: 1, fields }],
});
const text = (path: string, overrides: Partial<ResolvedField> = {}) => field({
  path, component: "text", value_type: "literal", repeatable: false, ...overrides,
});

test("buildDefaultValues creates simple fields, repeats and configured group rows", () => {
  const group = field({ path: "/items", initialRows: 2, fields: [text("/items/title"), field({
    path: "/items/count", component: "number", value_type: "literal", repeatable: false,
  }), field({ path: "/items/labels", component: "text", value_type: "literal", repeatable: true })] });
  assert.deepEqual(buildDefaultValues(form(text("/title"), group)), {
    title: "", items: [{ title: "", count: null, labels: [] }, { title: "", count: null, labels: [] }],
  });
});

test("emptyRow decodes relative JSON Pointers and builds nested groups independently", () => {
  const nested = field({ path: "/items/nested", initialRows: 1, fields: [text("/items/nested/a~1b")] });
  const group = field({ path: "/items", fields: [text("/items/a~1b"), nested] });
  const first = emptyRow(group); const second = emptyRow(group);
  assert.deepEqual(first, { "a/b": "", nested: [{ "a/b": "" }] });
  (first.nested as Record<string, unknown>[])[0]["a/b"] = "changed";
  assert.equal(((second.nested as Record<string, unknown>[])[0])["a/b"], "");
});

test("initialRows defaults to zero and respects non-repeatable cardinality", () => {
  assert.deepEqual(buildDefaultValues(form(field({ fields: [text("/items/title")] }))), { items: [] });
  assert.deepEqual(buildDefaultValues(form(field({ initialRows: 0, fields: [text("/items/title")] }))), { items: [] });
  assert.deepEqual(buildDefaultValues(form(field({ initialRows: 4, repeatable: false, fields: [text("/items/title")] }))), {
    items: [{ title: "" }],
  });
});

test("resolveTemplate propagates presentation-only initialRows from group templates", () => {
  const profile: Profile = {
    schema_version: 1, id: "profile", version: "1", label: "Perfil", entity_type: "work", class_uri: "urn:Work",
    status: "published", namespaces: {}, fields: { items: {
      label: "Itens", property_uri: "urn:items", value_type: "resource", max_occurs: null,
      fields: { title: { label: "Título", property_uri: "urn:title", value_type: "literal", max_occurs: 1 } },
    } },
  };
  const template: Template = {
    id: "template", version: "1", profile_id: "profile", profile_version: "1",
    sections: [{ id: "main", label: "Principal", order: 1, fields: [{
      bind: "/items", label: "Itens", component: "group", initialRows: 1,
      fields: [{ bind: "title", label: "Título", component: "text" }],
    }] }],
  };
  assert.equal(resolveTemplate(template, profile).sections[0].fields[0].initialRows, 1);
});

test("saved workspaces preserve unknown values, nulls, empty arrays and existing rows", () => {
  const group = field({ initialRows: 1, fields: [text("/items/title")] });
  assert.deepEqual(defaults(form(group), { items: [], other: { untouched: true }, nullable: null }), {
    items: [], other: { untouched: true }, nullable: null,
  });
  assert.deepEqual(defaults(form(group), { other: "preserved" }), { items: [], other: "preserved" });
  assert.deepEqual(defaults(form(group), { items: [{ title: "Saved" }] }), { items: [{ title: "Saved" }] });
});

test("serialization removes only fully empty group rows", () => {
  const group = field({ initialRows: 1, fields: [text("/items/title"), text("/items/value")] });
  assert.deepEqual(serialized(form(group), { items: [
    { title: "", value: "" }, { title: "Partial", value: "" }, { title: "", value: 0 }, { title: "", value: false },
  ] }), { items: [{ title: "Partial", value: "" }, { title: "", value: 0 }, { title: "", value: false }] });
});
