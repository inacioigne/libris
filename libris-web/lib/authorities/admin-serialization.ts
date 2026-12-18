import { serialized } from "@/lib/forms/serialization";
import { getJsonPointer, parseJsonPointer } from "@/lib/json-pointer";
import type { ResolvedField, ResolvedForm } from "@/lib/templates/resolve";
import type { AgentUpdateRequest } from "./types";

function clearOptionalFields(
  scope: Record<string, unknown>, fields: ResolvedField[], initial: unknown, parent = "",
) {
  for (const field of fields) {
    const pointer = field.path.slice(parent.length);
    const keys = parseJsonPointer(pointer);
    let owner: unknown = scope;
    for (const key of keys.slice(0, -1)) {
      owner = owner && typeof owner === "object" ? (owner as Record<string, unknown>)[key] : undefined;
    }
    if (!owner || typeof owner !== "object") continue;
    const record = owner as Record<string, unknown>;
    const key = keys.at(-1)!;
    const value = record[key];
    const original = getJsonPointer(initial, pointer);
    if (field.fields && Array.isArray(value)) {
      for (const [index, row] of value.entries()) {
        clearOptionalFields(row, field.fields, Array.isArray(original) ? original[index] : undefined, field.path);
      }
    } else if (!field.required && typeof value === "string" && !value.trim()) {
      delete record[key];
    } else if (field.repeatable && !field.required && Array.isArray(value)
        && value.every(item => typeof item === "string" && !item.trim())) {
      if (Array.isArray(original) && !original.length) record[key] = [];
      else delete record[key];
    }
  }
}

export function adminAgentRequest(
  form: ResolvedForm, values: Record<string, unknown>, initial?: Record<string, unknown>,
): AgentUpdateRequest {
  const data = serialized(form, values);
  for (const section of form.sections) clearOptionalFields(data, section.fields, initial);
  // Resolved fields and the loaded document share the API shape; the API validates all values.
  return {
    profile_id: form.profile_id,
    profile_version: form.profile_version,
    data: {
      preferred_label: data.preferred_label ?? "",
      sort_label: typeof data.sort_label === "string" && !data.sort_label.trim() ? null : data.sort_label ?? null,
      content: data.content ?? {},
      labels: data.labels ?? [],
      identifiers: data.identifiers ?? [],
    } as AgentUpdateRequest["data"],
  };
}

export function agentIssueField(pointer: string, form: ResolvedForm) {
  if (!pointer.startsWith("/data/") || /~(?![01])/u.test(pointer)) return undefined;
  const keys = parseJsonPointer(pointer).slice(1);
  const field = keys.join(".");
  const bind = "/" + keys.filter(key => !/^\d+$/.test(key)).join("/");
  function find(fields: ResolvedField[]): ResolvedField | undefined {
    for (const item of fields) {
      if (item.path === bind) return item;
      const child = item.fields && find(item.fields);
      if (child) return child;
    }
  }
  const resolved = find(form.sections.flatMap(section => section.fields));
  if (!resolved) return undefined;
  return resolved.repeatable && !resolved.fields && /^\d+$/.test(keys.at(-1)!) ? field + ".value" : field;
}
