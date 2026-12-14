export type Field = {
  id: string;
  ui: { control: string; label: string; help?: string };
  required_on_publish: boolean;
  max_occurs: number | null;
  lookup?: { kind: string; id: string };
  fields?: Field[];
};
export type Section = { id: string; label: string; fields: Field[] };

export function record(value: unknown): value is Record<string, unknown> {
  return !!value && typeof value === "object" && !Array.isArray(value);
}
function named(value: unknown): value is string {
  return typeof value === "string" && !!value.trim();
}
function fields(value: unknown): value is Field[] {
  return Array.isArray(value) && value.length > 0 && value.every(f =>
    record(f) && named(f.id) && record(f.ui) && named(f.ui.label) && named(f.ui.control)
    && (f.ui.help === undefined || typeof f.ui.help === "string")
    && typeof f.required_on_publish === "boolean"
    && (f.max_occurs === null || (typeof f.max_occurs === "number" && Number.isSafeInteger(f.max_occurs) && f.max_occurs >= 1))
    && (f.ui.control !== "group" && f.fields === undefined || fields(f.fields))
    && (f.ui.control !== "autocomplete" || record(f.lookup) && named(f.lookup.kind) && named(f.lookup.id))
  ) && unique(value.map(f => f.id));
}
function unique(ids: string[]) {
  return new Set(ids).size === ids.length;
}
export function formSections(value: unknown): value is Section[] {
  return Array.isArray(value) && value.length > 0 && value.every(s =>
    record(s) && named(s.id) && named(s.label) && fields(s.fields)
  ) && unique(value.map(s => s.id)) && unique(value.flatMap((s: Section) => s.fields.map(f => f.id)));
}
