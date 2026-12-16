export type WorkspaceProfileBinding = {
  entity_key: "$";
  profile_id: string;
  profile_version: string;
};

export type WorkspaceCreate = {
  content: Record<string, unknown>;
  profiles: [WorkspaceProfileBinding];
};

export type WorkspaceCreated = {
  id: string;
};

export type WorkspaceDetail = {
  id: string;
  state: string;
  revision: number;
  content: Record<string, unknown>;
  profiles: { entity_key: string; profile_id: string; profile_version: string }[];
};
