import type { CatalogingEntityType } from "../profiles/types";
export type { CatalogingEntityType } from "../profiles/types";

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

/** Modern recursive profile contract served by /schema/profiles. */
export type { Profile, ProfileField, ProfileConstraints, ProfileLookup, ProfileList, ProfileSummary } from "../profiles/types";
