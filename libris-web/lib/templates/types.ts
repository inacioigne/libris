export type TemplateList = string[];


export interface Template {
  id: string;
  name: string;
  version: number;
  resource_class: string;
  ontology: string;
  status: string;
  sections: any[];
}