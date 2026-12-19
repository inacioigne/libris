import { parseJsonPointer } from "@/lib/json-pointer";
import type { ResolvedField } from "@/lib/templates/resolve";


export function buildFieldDefault(field: ResolvedField, includeInitialRows: boolean): unknown {
  if (Object.prototype.hasOwnProperty.call(field, "defaultValue")) return structuredClone(field.defaultValue);
  if (field.component === "group" || field.repeatable) {
    const requested = field.initialRows ?? 0;
    const count = includeInitialRows && Number.isInteger(requested) && requested >= 0
      ? Math.max(0, Math.min(requested, field.maxOccurs ?? Infinity, field.repeatable ? Infinity : 1)) : 0;
    return Array.from({ length: count }, () => field.component === "group" ? emptyRow(field, includeInitialRows) : emptyValue(field));
  }
  return emptyValue(field);
}

export function emptyValue(field: ResolvedField): unknown {
  if (field.component === "number") return null;
  if (field.component === "authority-autocomplete" || field.component === "vocabulary-autocomplete") return "";
  if (field.component === "boolean" || field.value_type === "reference" || field.value_type === "resource") return null;
  return "";
}

/** Creates a fresh empty occurrence for a resolved group, without React dependencies. */
export function emptyRow(group: ResolvedField, includeInitialRows = true): Record<string, unknown> {
  const row: Record<string, unknown> = {};
  for (const child of group.fields ?? []) {
    const relative = child.path === group.path || child.path.startsWith(`${group.path}/`)
      ? child.path.slice(group.path.length)
      : child.path;
    const segments = parseJsonPointer(relative);
    if (!segments.length) continue;
    let parent = row;
    for (const segment of segments.slice(0, -1)) {
      const existing = parent[segment];
      if (!existing || typeof existing !== "object" || Array.isArray(existing)) parent[segment] = {};
      parent = parent[segment] as Record<string, unknown>;
    }
    parent[segments.at(-1)!] = buildFieldDefault(child, includeInitialRows);
  }
  return row;
}
