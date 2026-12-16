export type TemplateList = string[];


export interface Template {
  id: string;
  name: string;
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
