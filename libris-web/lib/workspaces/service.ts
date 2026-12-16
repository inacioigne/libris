import "server-only";

import { authenticatedApiFetch } from "@/lib/api/client";
import type { ApiResult } from "@/lib/api/types";
import type { WorkspaceCreate, WorkspaceCreated } from "./types";

export type WorkspaceList = {
  items: {
    id: string;
    state: string;
    revision: number;
    title: string | null;
    authors: string[];
    updated_at: string;
  }[];
  total: number;
  limit: number;
  offset: number;
};

type ListResult =
  | { status: "ok"; data: WorkspaceList }
  | { status: "unauthenticated" }
  | { status: "error" };

export async function listWorkspaces({
  limit,
  offset,
}: {
  limit: number;
  offset: number;
}): Promise<ListResult> {
  const result = await authenticatedApiFetch<WorkspaceList>("/bibliographic/workspaces", {
    query: { limit, offset },
  });
  if (result.status === "ok") {
    return { status: "ok", data: result.data };
  }
  if (result.status === "unauthenticated") return { status: "unauthenticated" };
  return { status: "error" };
}

const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export async function createWorkspace(payload: WorkspaceCreate): Promise<ApiResult<WorkspaceCreated>> {
  return postWorkspace("/bibliographic/workspaces", payload);
}

export async function updateWorkspace(id: string, revision: number, payload: WorkspaceCreate["content"]): Promise<ApiResult<void>> {
  return authenticatedApiFetch<void>(`/bibliographic/workspaces/${id}`, {
    method: "PUT",
    headers: { "If-Match": `"${revision}"` },
    json: payload,
  });
}

async function postWorkspace(path: string, payload: WorkspaceCreate | { template_id: string }): Promise<ApiResult<WorkspaceCreated>> {
  const result = await authenticatedApiFetch<unknown>(path, {
    method: "POST",
    json: payload,
  });
  if (result.status !== "ok") return result;

  const { data, statusCode } = result;
  if (statusCode !== 201 || !data || typeof data !== "object" ||
      !("id" in data) || typeof data.id !== "string" || !uuid.test(data.id)) {
    return { status: "error", statusCode, reason: "invalid_response" };
  }
  return { ...result, data: { id: data.id } };
}

export async function getWorkspace(id: string) {
  if (!uuid.test(id)) return { status: "not_found" } as const;
  return authenticatedApiFetch<{
    id: string;
    state: string;
    revision: number;
    content: Record<string, unknown>;
    profiles: WorkspaceCreate["profiles"];
  }>(`/bibliographic/workspaces/${id}`);
}
