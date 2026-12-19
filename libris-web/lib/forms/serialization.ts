import type { ResolvedForm } from "@/lib/templates/resolve";
import { getJsonPointer, parseJsonPointer } from "@/lib/json-pointer";
import { buildDefaultValues, fillMissingDefaults } from "./buildDefaultValues";

function transform(form: ResolvedForm, document: Record<string, unknown>, forEditing: boolean) {
  const output = structuredClone(document);
  function visit(fields: ResolvedForm["sections"][number]["fields"], scope: Record<string, unknown>, parent: string) {
    for (const field of fields) {
      const pointer = field.path.slice(parent.length);
      const value = getJsonPointer(scope, pointer);
      if (field.fields) {
        const rows = Array.isArray(value) ? value : [value];
        const retainedRows = forEditing ? rows : rows.filter(row => !isEmptyGroupRow(field, row));
        if (!forEditing && Array.isArray(value)) assign(scope, pointer, retainedRows);
        for (const row of retainedRows) {
          if (row && typeof row === "object") visit(field.fields, row as Record<string, unknown>, field.path);
        }
      } else if (field.repeatable && Array.isArray(value)) {
        assign(scope, pointer, value.map(item => {
          const wrapped = item !== null && typeof item === "object" && "value" in item;
          if (forEditing) return wrapped ? item : { value: item };
          return wrapped ? item.value : item;
        }).filter(item => forEditing || field.component !== "vocabulary-autocomplete" || (item !== "" && item != null)));
      } else if (forEditing && value === undefined) {
        assign(scope, pointer, field.repeatable ? [] : "");
      }
    }
  }
  for (const section of form.sections) visit(section.fields, output, "");
  return output;
}

function isEmptyGroupRow(field: ResolvedForm["sections"][number]["fields"][number], value: unknown): boolean {
  if (!value || typeof value !== "object" || Array.isArray(value)) return true;
  const row = value as Record<string, unknown>;
  const children = field.fields ?? [];
  const representedKeys = new Set(children.flatMap(child => parseJsonPointer(child.path.slice(field.path.length)).slice(0, 1)));
  if (Object.keys(row).some(key => !representedKeys.has(key))) return false;
  return children.every(child => {
    const childValue = getJsonPointer(value, child.path.slice(field.path.length));
    if (childValue === undefined || childValue === null || childValue === "") return true;
    if (Array.isArray(childValue)) {
      if (child.fields) return childValue.every(row => isEmptyGroupRow(child, row));
      return childValue.length === 0 || childValue.every(item => item === "" || item === null ||
        (item && typeof item === "object" && "value" in item && ((item as { value?: unknown }).value === "" || (item as { value?: unknown }).value == null)));
    }
    if (child.fields && typeof childValue === "object") return isEmptyGroupRow(child, childValue);
    if (typeof childValue === "object") return Object.keys(childValue).length === 0;
    return false;
  });
}

function assign(scope: Record<string, unknown>, pointer: string, value: unknown) {
  const segments = parseJsonPointer(pointer);
  for (const key of segments.slice(0, -1)) {
    if (!scope[key] || typeof scope[key] !== "object") scope[key] = {};
    scope = scope[key] as Record<string, unknown>;
  }
  scope[segments.at(-1)!] = value;
}

export function defaults(form: ResolvedForm, initial?: Record<string, unknown>) {
  const defaults = buildDefaultValues(form);
  const seeded = initial === undefined ? defaults : fillMissingDefaults(form, initial);
  return transform(form, seeded, true);
}
export function serialized(form: ResolvedForm, values: Record<string, unknown>) {
  return transform(form, values, false);
}
