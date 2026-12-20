"use server";

import { deleteWorkspace } from "@/lib/workspaces/service";

export async function deleteSavedWorkspace(workspaceId: string) {
  const result = await deleteWorkspace(workspaceId);
  return { status: result.status };
}
