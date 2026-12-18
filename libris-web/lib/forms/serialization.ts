import type { ResolvedForm } from "@/lib/templates/resolve";
import { getJsonPointer, parseJsonPointer } from "@/lib/json-pointer";

function transform(form: ResolvedForm, document: Record<string, unknown>, forEditing: boolean) {
  const output = structuredClone(document);
  function visit(fields: ResolvedForm["sections"][number]["fields"], scope: Record<string, unknown>, parent: string) {
    for (const field of fields) {
      const pointer = field.path.slice(parent.length);
      const value = getJsonPointer(scope, pointer);
      if (field.fields) {
        for (const row of Array.isArray(value) ? value : [value]) {
          if (row && typeof row === "object") visit(field.fields, row as Record<string, unknown>, field.path);
        }
      } else if (field.repeatable && Array.isArray(value)) {
        assign(scope, pointer, value.map(item => {
          const wrapped = item !== null && typeof item === "object" && "value" in item;
          if (forEditing) return wrapped ? item : { value: item };
          return wrapped ? item.value : item;
        }));
      } else if (forEditing && value === undefined) {
        assign(scope, pointer, field.repeatable ? [] : "");
      }
    }
  }
  for (const section of form.sections) visit(section.fields, output, "");
  return output;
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
  return transform(form, initial ?? {}, true);
}
export function serialized(form: ResolvedForm, values: Record<string, unknown>) {
  return transform(form, values, false);
}
