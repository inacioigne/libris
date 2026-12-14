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
