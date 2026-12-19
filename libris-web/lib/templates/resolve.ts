import type { Profile, ProfileField } from "@/lib/profiles/types";
import { parseJsonPointer } from "@/lib/json-pointer";
import type { Template, TemplateField, TemplateSection } from "./types";

export type ResolvedField = {
  path: string;
  label: string;
  component: string;
  value_type: ProfileField["value_type"];
  required: boolean;
  repeatable: boolean;
  maxOccurs?: number | null;
  defaultValue?: unknown;
  initialRows?: number;
  constraints?: ProfileField["constraints"];
  lookup?: ProfileField["lookup"];
  type?: string;
  property?: string;
  placeholder?: string;
  options?: string[];
  fields?: ResolvedField[];
};

export type ResolvedSection = Omit<TemplateSection, "fields"> & { fields: ResolvedField[] };
export type ResolvedForm = { id: string; version: string; profile_id: string; profile_version: string; sections: ResolvedSection[] };

function bindOf(field: TemplateField, parentPath: string[]): { path: string; segments: string[] } {
  if (field.bind) {
    const segments = parseJsonPointer(field.bind.startsWith("/") ? field.bind : `/${field.bind}`);
    const resolvedSegments = field.bind.startsWith("/") ? segments : [...parentPath, ...segments];
    return { path: `/${resolvedSegments.map(escapePointerSegment).join("/")}`, segments: resolvedSegments };
  }
  throw new Error(`Template field '${field.label}' has no profile bind.`);
}

function escapePointerSegment(segment: string): string {
  return segment.replace(/~/g, "~0").replace(/\//g, "~1");
}

function resolveProfileField(profile: Profile, segments: string[]): ProfileField | undefined {
  let fields: Record<string, ProfileField> | undefined = profile.fields;
  let field: ProfileField | undefined;
  for (const segment of segments) {
    field = fields?.[segment];
    if (!field) return undefined;
    fields = field.fields ?? undefined;
  }
  return field;
}

function resolveField(field: TemplateField, profile: Profile, parentPath: string[] = []): ResolvedField {
  const binding = bindOf(field, parentPath);
  const { path, segments } = binding;
  const profileField = resolveProfileField(profile, segments);
  if (!profileField || typeof profileField !== "object") {
    throw new Error(`Template bind '${path}' does not exist in profile '${profile.id}'.`);
  }
  const metadata = profileField as ProfileField;
  const childFields = field.fields?.map((child) => resolveField(child, profile, segments));
  return {
    path,
    label: field.label || metadata.label,
    component: field.component,
    value_type: metadata.value_type,
    required: field.required ?? (metadata.min_occurs_on_publish ?? 0) > 0,
    repeatable: field.multiple ?? metadata.max_occurs === null,
    maxOccurs: metadata.max_occurs,
    ...(Object.prototype.hasOwnProperty.call(field, "default") ? { defaultValue: structuredClone(field.default) } : {}),
    ...(field.component === "group" && Number.isInteger(field.initialRows) && (field.initialRows as number) >= 0
      ? { initialRows: field.initialRows as number } : {}),
    constraints: metadata.constraints ?? field.validation,
    lookup: metadata.lookup ?? undefined,
    type: field.type,
    property: field.property,
    placeholder: typeof field.placeholder === "string" ? field.placeholder : undefined,
    options: Array.isArray(field.options) ? field.options.filter((item): item is string => typeof item === "string") : undefined,
    ...(childFields ? { fields: childFields } : {}),
  };
}

export function resolveTemplate(template: Template, profile: Profile): ResolvedForm {
  const profileId = template.profile_id ?? template.profile?.id;
  const profileVersion = template.profile_version ?? template.profile?.version;
  if (profileId !== profile.id || profileVersion !== profile.version) {
    throw new Error(`Template '${template.id}' references a different profile version.`);
  }
  return {
    id: template.id,
    version: template.version,
    profile_id: profile.id,
    profile_version: profile.version,
    sections: [...template.sections]
      .sort((a, b) => a.order - b.order)
      .map((section) => ({ ...section, fields: section.fields.map((field) => resolveField(field, profile)) })),
  };
}

export { parseJsonPointer };
