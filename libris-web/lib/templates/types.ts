export type TemplateList = TemplateSummary[];

export interface TemplateSummary {
  id: string;
  name?: string | null;
  label?: string | null;
  version: string;
  entity_type?: "work" | "instance" | "item" | null;
  description?: string | null;
}


export interface Template {
  id: string;
  name?: string | null;
  label?: string | null;
  version: string;
  resource_class: string;
  ontology: string;
  status: string;
  profile_id: string;
  profile_version: string;
  sections: TemplateSection[];
}
export interface TemplateSection {
  id: string;
  label: string;
  order: number;
  fields: TemplateField[];
}

export interface TemplateField {
  id: string;
  bind?: string;
  property: string;
  label: string;
  type: string;
  component: string;
  required: boolean;
  multiple: boolean;
  validation?: { min_length?: number; max_length?: number };
  fields?: TemplateField[];
}
