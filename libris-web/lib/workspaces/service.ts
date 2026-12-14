import "server-only";

import { authenticatedApiFetch } from "@/lib/api/client";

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
