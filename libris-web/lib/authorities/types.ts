import type { JsonObject } from "@/lib/workspaces/types";

export type AgentStatus = "active" | "inactive";
export type AgentSearchStatus = AgentStatus | "all";
export type AgentLabelType = "variant" | "alternative" | "abbreviated";
export type AgentMatchLevel = "conflict" | "high" | "possible";
export type AgentSearchMatchType = "preferred_label" | "alternative_label" | "identifier";
export type AgentContent = JsonObject;
export type AgentRequestOptions = { signal?: AbortSignal };

export type AgentLabelInput = {
  label: string;
  label_type: AgentLabelType;
  language?: string | null;
};
export type AgentLabelDetail = { label: string; label_type: string; language: string | null };
export type AgentMatchedIdentifier = { scheme: string; value: string };
export type AgentIdentifierInput = AgentMatchedIdentifier & { uri?: string | null };
export type AgentIdentifierDetail = Required<AgentIdentifierInput>;

export type AgentCreateDocument = {
  preferred_label: string;
  sort_label?: string | null;
  content?: AgentContent;
  labels?: AgentLabelInput[];
  identifiers?: AgentIdentifierInput[];
};
export type AgentDocument = {
  preferred_label: string;
  sort_label: string | null;
  content: AgentContent;
  labels: AgentLabelDetail[];
  identifiers: AgentIdentifierDetail[];
};
export type AgentUpdateDocument = Omit<AgentDocument, "labels" | "identifiers"> & {
  labels: (AgentLabelInput | AgentLabelDetail)[];
  identifiers: AgentIdentifierInput[];
};
export type AgentMatchDocument = {
  preferred_label?: string;
  sort_label?: string | null;
  content?: AgentContent;
  labels?: Partial<AgentLabelDetail>[];
  identifiers?: Partial<AgentIdentifierInput>[];
};

type AgentProfile = { profile_id: string; profile_version: string };
type StoredProfile = { profile_id: string | null; profile_version: string | null };
export type AgentCreateRequest = AgentProfile & { data: AgentCreateDocument };
export type AgentUpdateRequest = AgentProfile & { data: AgentUpdateDocument };
export type AgentMatchRequest = AgentProfile & {
  data: AgentMatchDocument;
  exclude_id?: string | null;
  limit?: number;
};

// Pydantic não restringe o status das respostas aos filtros conhecidos.
export type AgentReference = {
  id: string;
  preferred_label: string;
  class_uri: string;
  status: string;
};
export type AgentCreated = AgentReference & { type: "agent"; current_revision: number };
export type AgentDetail = Omit<AgentCreated, "preferred_label"> & StoredProfile & {
  data: AgentDocument;
  created_at: string;
  updated_at: string;
};
export type AgentSearchParams = {
  q?: string;
  class_uri?: string;
  profile_id?: string;
  status?: AgentSearchStatus;
  limit?: number;
  offset?: number;
} & ({ scheme: string; identifier: string } | { scheme?: never; identifier?: never });
export type AgentSearchItem = AgentCreated & StoredProfile & {
  matched_label: string | null;
  match_type: AgentSearchMatchType | null;
  matched_identifier: AgentMatchedIdentifier | null;
};
export type AgentSearchResult = {
  items: AgentSearchItem[];
  total: number;
  limit: number;
  offset: number;
};
export type AgentResolveRequest = { ids: string[] };
export type AgentResolveResponse = { items: AgentReference[]; missing_ids: string[] };
export type AgentMatchReason = { code: string; message: string };
export type AgentMatchItem = AgentReference & {
  level: AgentMatchLevel;
  blocking: boolean;
  reasons: AgentMatchReason[];
};
export type AgentMatchResult = {
  items: AgentMatchItem[];
  has_conflicts: boolean;
  has_matches: boolean;
  has_more: boolean;
};
