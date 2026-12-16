"use server";

import { redirect } from "next/navigation";
import { createWorkspace, updateWorkspace } from "@/lib/workspaces/service";

function workspaceContent(formData: FormData) {
  const mainTitle = formData.get("mainTitle");
  const subtitle = formData.get("subtitle");
  const title: Record<string, string> = {};
  if (typeof mainTitle === "string" && mainTitle.trim()) title.main_title = mainTitle;
  if (typeof subtitle === "string" && subtitle.trim()) title.subtitle = subtitle;
  return Object.keys(title).length ? { title } : {};
}

export async function saveDraft(formData: FormData) {
  const profileId = formData.get("profile_id");
  const profileVersion = formData.get("profile_version");
  if (typeof profileId !== "string" || typeof profileVersion !== "string") {
    throw new Error("Perfil bibliográfico inválido.");
  }

  const result = await createWorkspace({
    content: workspaceContent(formData),
    profiles: [{ entity_key: "$", profile_id: profileId, profile_version: profileVersion }],
  });
  if (result.status === "unauthenticated") {
    redirect(`/api/auth/login?returnTo=${encodeURIComponent("/admin/workspaces")}`);
  }
  if (result.status !== "ok") {
    throw new Error("Não foi possível salvar o rascunho. Tente novamente.");
  }
  redirect(`/admin/workspaces/${encodeURIComponent(result.data.id)}/edit`);
}

export async function updateDraft(formData: FormData) {
  const workspaceId = formData.get("workspace_id");
  const revision = formData.get("revision");
  if (typeof workspaceId !== "string" || !/^[0-9a-f-]{36}$/i.test(workspaceId) ||
      typeof revision !== "string" || !/^\d+$/.test(revision)) {
    throw new Error("Catalogação inválida.");
  }

  const result = await updateWorkspace(workspaceId, Number(revision), workspaceContent(formData));
  if (result.status === "unauthenticated") {
    redirect(`/api/auth/login?returnTo=${encodeURIComponent(`/admin/workspaces/${workspaceId}/edit`)}`);
  }
  if (result.status !== "ok") {
    throw new Error("Não foi possível salvar o rascunho. Atualize a página e tente novamente.");
  }
  redirect(`/admin/workspaces/${encodeURIComponent(workspaceId)}/edit`);
}
