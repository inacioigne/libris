export type WorkspaceProfileBinding = {
  entity_key: string;
  profile_id: string;
  profile_version: string;
};

export type WorkspaceCreate = {
  content: JsonObject;
  profiles: WorkspaceProfileBinding[];
  template_id?: string;
  template_version?: string;
};

export type JsonValue = string | number | boolean | null | JsonObject | JsonValue[];
export type JsonObject = { [key: string]: JsonValue };

export type WorkspaceCreated = {
  id: string;
};

export type WorkspaceDetail = {
  id: string;
  state: string;
  revision: number;
  valid: boolean;
  content: JsonObject;
  profiles: { entity_key: string; profile_id: string; profile_version: string }[];
  template: { id: string; version: string } | null;
};
