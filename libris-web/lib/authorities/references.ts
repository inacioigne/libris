import { getJsonPointer } from "../json-pointer";
import type { ResolvedField, ResolvedForm } from "../templates/resolve";

export function isAuthorityId(value: unknown): value is string {
  return typeof value === "string" && /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i.test(value);
}

export function collectAuthorityReferences(form: ResolvedForm, content: Record<string, unknown>) {
  const ids = new Set<string>();
  function visit(fields: ResolvedField[], parent: string, scope: unknown) {
    for (const field of fields) {
      const value = getJsonPointer(scope, field.path.slice(parent.length));
      for (const item of Array.isArray(value) ? value : [value]) {
        if (field.fields) visit(field.fields, field.path, item);
        else if (field.lookup?.kind === "authority" && field.lookup.id === "agent" && isAuthorityId(item))
          ids.add(item.toLowerCase());
      }
    }
  }
  for (const section of form.sections) visit(section.fields, "", content);
  return [...ids];
}

const classes: Record<string, string> = Object.fromEntries(Object.entries({
  Person: "Pessoa", Organization: "Organização", Meeting: "Evento", Family: "Família",
  Jurisdiction: "Jurisdição", Agent: "Agente",
}).map(([key, label]) => ["http://id.loc.gov/ontologies/bibframe/" + key, label]));
export function authorityClass(uri: string) { return classes[uri] ?? "Agente"; }
