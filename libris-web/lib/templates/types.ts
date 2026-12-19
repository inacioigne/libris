import type { CatalogingEntityType } from "../profiles/types";

export type TemplateList = TemplateSummary[];

export interface TemplateSummary {
  id: string;
  name?: string | null;
  label?: string | null;
  version: string;
  entity_type?: CatalogingEntityType | null;
  description?: string | null;
}


export interface Template {
  id: string;
  name?: string | null;
  label?: string | null;
  version: string;
  resource_class?: string;
  ontology?: string;
  status?: string;
  profile_id?: string;
  profile_version?: string;
  profile?: { id: string; version: string };
  entity_type?: CatalogingEntityType;
  schema_version?: number;
  description?: string;
  locale?: string;
  sections: TemplateSection[];
}
export interface TemplateSection {
  id: string;
  label: string;
  order: number;
  fields: TemplateField[];
}

export interface TemplateField {
  id?: string;
  bind?: string;
  property?: string;
  label: string;
  type?: string;
  component: string;
  required?: boolean;
  multiple?: boolean;
  initialRows?: number;
  default?: unknown;
  validation?: { min_length?: number | null; max_length?: number | null; [key: string]: unknown };
  layout?: { columns?: number | null; [key: string]: unknown };
  fields?: TemplateField[];
  [key: string]: unknown;
}
