import "server-only";

import { authenticatedApiFetch } from "@/lib/api/client";
import type { ApiResult } from "@/lib/api/types";
import type { WorkspaceCreate, WorkspaceCreated, WorkspaceDetail } from "./types";
import { resolveAgents } from "@/lib/authorities/service";
import { isAuthorityId } from "@/lib/authorities/references";
import type { AgentReference } from "@/lib/authorities/types";

export type PresentedAgent = { id: string; preferred_label: string | null; status: string | null; resolution: "resolved" | "missing" | "invalid" | "error" };

/** Presentation-only resolution. The workspace's authors array remains UUIDs. */
export async function resolveWorkspaceAgents(ids: readonly string[]): Promise<Map<string, PresentedAgent>> {
  const result = new Map<string, PresentedAgent>();
  const unique = new Map<string, string>();
  for (const id of ids) {
    const key = id.toLowerCase();
    if (!unique.has(key)) unique.set(key, id);
    if (!isAuthorityId(id)) result.set(key, { id, preferred_label: null, status: null, resolution: "invalid" });
  }
  const valid = [...unique.entries()].filter(([, id]) => isAuthorityId(id));
  for (let start = 0; start < valid.length; start += 100) {
    const batch = valid.slice(start, start + 100);
    const response = await resolveAgents(batch.map(([, id]) => id)).catch(() => null);
    if (response?.status !== "ok") {
      for (const [key, id] of batch) result.set(key, { id, preferred_label: null, status: null, resolution: "error" });
      continue;
    }
    const found = new Map<string, AgentReference>(response.data.items.map(item => [item.id.toLowerCase(), item]));
    const missing = new Set(response.data.missing_ids.map(id => id.toLowerCase()));
    for (const [key, id] of batch) {
      const agent = found.get(key);
      result.set(key, agent
        ? { id, preferred_label: agent.preferred_label, status: agent.status, resolution: "resolved" }
        : { id, preferred_label: null, status: null, resolution: missing.has(key) ? "missing" : "error" });
    }
  }
  return result;
}

export type WorkspaceList = {
  items: {
    id: string;
    state: string;
    revision: number;
    valid: boolean;
    template: { id: string; version: string } | null;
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

export type WorkspaceSummary = {
  total: number;
  open: number;
  validated: number;
  published: number;
};

export async function getWorkspaceSummary(): Promise<
  | { status: "ok"; data: WorkspaceSummary }
  | { status: "unauthenticated" }
  | { status: "error" }
> {
  const summary: WorkspaceSummary = { total: 0, open: 0, validated: 0, published: 0 };
  let offset = 0;

  while (true) {
    const result = await listWorkspaces({ limit: 100, offset });
    if (result.status !== "ok") return result;

    const { items, total, limit } = result.data;
    summary.total = total;
    for (const workspace of items) {
      if (workspace.state === "published") summary.published += 1;
      else if (workspace.state === "open") {
        if (workspace.valid) summary.validated += 1;
        else summary.open += 1;
      }
    }

    if (offset + items.length >= total) return { status: "ok", data: summary };
    if (items.length === 0 || limit <= 0) return { status: "error" };
    offset += limit;
  }
}

const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export async function createWorkspace(payload: WorkspaceCreate): 
Promise<ApiResult<WorkspaceCreated>> {

  // console.log("[DEGUB..] ", payload);
  return postWorkspace("/bibliographic/workspaces", payload);
}

export async function updateWorkspace(id: string, revision: number, payload: WorkspaceCreate["content"]): Promise<ApiResult<void>> {
  return authenticatedApiFetch<void>(`/bibliographic/workspaces/${id}`, {
    method: "PUT",
    headers: { "If-Match": `"${revision}"` },
    json: payload,
  });
}

export type WorkspaceValidation = { workspace_id: string; revision: number; valid: boolean; errors: { code: string; message: string; field: string }[]; warnings: { code: string; message: string; field: string }[] };
export type WorkspacePublication = { workspace_id: string; revision: number; state: "published"; records: { entity_key: string; entity_type: string; id: string; published_at: string | null }[] };

export async function validateWorkspace(id: string) {
  if (!uuid.test(id)) return { status: "not_found" } as const;
  return authenticatedApiFetch<WorkspaceValidation>(`/bibliographic/workspaces/${id}/validation`, { method: "POST" });
}

export async function publishWorkspace(id: string) {
  if (!uuid.test(id)) return { status: "not_found" } as const;
  return authenticatedApiFetch<WorkspacePublication>(`/bibliographic/workspaces/${id}/publication`, { method: "POST" });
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
  return authenticatedApiFetch<WorkspaceDetail>(`/bibliographic/workspaces/${id}`);
}

export async function deleteWorkspace(id: string) {
  if (!uuid.test(id)) return { status: "not_found" } as const;
  return authenticatedApiFetch<void>(`/bibliographic/workspaces/${id}`, { method: "DELETE" });
}
