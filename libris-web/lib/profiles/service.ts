import "server-only";

import { publicApiFetch } from "@/lib/api/client";
import type { ApiResult } from "@/lib/api/types";
import type { Profile, ProfileList, ProfileSummary } from "./types";

export async function listProfiles(entityType?: Profile["entity_type"]): Promise<ApiResult<ProfileList>> {
  return publicApiFetch<ProfileList>("/schema/profiles", {
    query: { entity_type: entityType },
  });
}

export async function getProfile(id: string): Promise<ApiResult<Profile>> {
  return publicApiFetch<Profile>(`/schema/profiles/${encodeURIComponent(id)}`);
}

export async function getProfileVersion(id: string, version: string): Promise<ApiResult<Profile>> {
  return publicApiFetch<Profile>(
    `/schema/profiles/${encodeURIComponent(id)}/versions/${encodeURIComponent(version)}`,
  );
}

export type { Profile, ProfileList, ProfileSummary } from "./types";
