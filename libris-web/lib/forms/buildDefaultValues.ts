import { parseJsonPointer } from "@/lib/json-pointer";
import type { ResolvedForm } from "@/lib/templates/resolve";
import { buildGroupDefaults } from "./groupDefaults";

function simpleDefault(field: ResolvedForm["sections"][number]["fields"][number], includeInitialRows = true): unknown {
  if (Object.prototype.hasOwnProperty.call(field, "defaultValue")) return structuredClone(field.defaultValue);
  if (field.component === "group") return buildGroupDefaults(field, includeInitialRows);
  if (field.repeatable) return [];
  if (field.component === "authority-autocomplete" || field.component === "vocabulary-autocomplete") return "";
  if (field.component === "number" || field.component === "boolean" || field.value_type === "resource" || field.value_type === "reference") return null;
  return "";
}

export function buildDefaultValues(template: ResolvedForm, options: { includeInitialRows?: boolean } = {}): Record<string, unknown> {
  const includeInitialRows = options.includeInitialRows ?? true;
  const values: Record<string, unknown> = {};
  function assign(pointer: string, value: unknown) {
    const segments = parseJsonPointer(pointer);
    if (!segments.length) return;
    let parent = values;
    for (const segment of segments.slice(0, -1)) {
      const existing = parent[segment];
      if (!existing || typeof existing !== "object" || Array.isArray(existing)) parent[segment] = {};
      parent = parent[segment] as Record<string, unknown>;
    }
    parent[segments.at(-1)!] = value;
  }
  function visit(fields: ResolvedForm["sections"][number]["fields"]) {
    for (const field of fields) {
      if (field.fields) {
        assign(field.path, buildGroupDefaults(field, includeInitialRows));
        continue;
      }
      assign(field.path, simpleDefault(field, includeInitialRows));
    }
  }
  for (const section of template.sections) visit(section.fields);
  return values;
}

/** Fill only absent paths; explicit nulls and empty arrays in saved workspaces remain authoritative. */
export function fillMissingDefaults(template: ResolvedForm, values: Record<string, unknown>): Record<string, unknown> {
  const output = buildDefaultValues(template, { includeInitialRows: false });
  function overlay(target: unknown, source: unknown): unknown {
    if (source === undefined) return target;
    if (Array.isArray(source)) return structuredClone(source);
    if (source && typeof source === "object") {
      const result = target && typeof target === "object" && !Array.isArray(target)
        ? target as Record<string, unknown> : {};
      for (const [key, value] of Object.entries(source as Record<string, unknown>)) result[key] = overlay(result[key], value);
      return result;
    }
    return structuredClone(source);
  }
  const merged = overlay(output, values) as Record<string, unknown>;
  // Root overlay preserves unknown bibliographic properties and treats arrays as indivisible values.
  return merged;
}

