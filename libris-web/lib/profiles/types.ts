export type CatalogingEntityType = "work" | "instance" | "item" | "agent";

export type ProfileSummary = {
  id: string;
  entity_type: CatalogingEntityType;
  label: string;
  recommended_version: string;
};

export type ProfileList = { items: ProfileSummary[] };

export type ProfileConstraints = {
  min_length?: number | null;
  max_length?: number | null;
  non_blank?: boolean | null;
  [key: string]: unknown;
};

export type ProfileLookup = {
  kind: string;
  id: string;
  scheme_uri?: string | null;
  [key: string]: unknown;
};

export type ProfileField = {
  label: string;
  property_uri: string;
  class_uri?: string | null;
  value_type: "literal" | "resource" | "reference";
  datatype?: string | null;
  min_occurs_on_publish?: number | null;
  max_occurs?: number | null;
  lookup?: ProfileLookup | null;
  constraints?: ProfileConstraints | null;
  fields?: Record<string, ProfileField> | null;
  [key: string]: unknown;
};

export type Profile = {
  schema_version: number;
  id: string;
  version: string;
  label: string;
  entity_type: CatalogingEntityType;
  class_uri: string;
  status: string;
  namespaces: Record<string, string>;
  fields: Record<string, ProfileField>;
  [key: string]: unknown;
};
