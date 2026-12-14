export type CatalogingEntityType = "work" | "instance" | "item";

export type CatalogingProfileSummary = {
  id: string;
  entity_type: CatalogingEntityType;
  label: string;
  recommended_version: string;
};

export type CatalogingProfileList = { items: CatalogingProfileSummary[] };

export type CatalogingProfileVersion = {
  id: string;
  version: string;
  entity_type: CatalogingEntityType;
  label: string;
  sections: unknown[];
  [key: string]: unknown;
};
