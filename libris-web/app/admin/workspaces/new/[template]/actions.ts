"use server";

import { redirect } from "next/navigation";
import { createWorkspace, updateWorkspace, validateWorkspace, publishWorkspace } from "@/lib/workspaces/service";
import type { JsonObject } from "@/lib/workspaces/types";

function workspaceContent(formData: FormData) {
  const serialized = formData.get("content_json");
  if (typeof serialized === "string") {
    const parsed: unknown = JSON.parse(serialized);
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) throw new Error("Conteúdo do workspace inválido.");
    return parsed as JsonObject;
  }
  const mainTitle = formData.get("mainTitle") ?? formData.get("main_title");
  const subtitle = formData.get("subtitle");
  const title: Record<string, string> = {};
  if (typeof mainTitle === "string" && mainTitle.trim()) title.main_title = mainTitle;
  if (typeof subtitle === "string" && subtitle.trim()) title.subtitle = subtitle;
  return Object.keys(title).length ? { title } : {};
}

export async function saveDraft(formData: FormData) {

  const profileId = formData.get("profile_id");
  const profileVersion = formData.get("profile_version");
  const templateId = formData.get("template_id");
  const templateVersion = formData.get("template_version");

  if (typeof profileId !== "string" || typeof profileVersion !== "string" ||
      typeof templateId !== "string" || typeof templateVersion !== "string") {
    throw new Error("Perfil bibliográfico inválido.");
  }

  const result = await createWorkspace({
    content: workspaceContent(formData),
    profiles: [{ entity_key: "$", profile_id: profileId, profile_version: profileVersion }],
    template_id: templateId,
    template_version: templateVersion,
  });

  if (result.status === "unauthenticated") {
    redirect(`/api/auth/login?returnTo=${encodeURIComponent("/admin/workspaces")}`);
  }
  if (result.status !== "ok") {
    throw new Error("Não foi possível salvar o rascunho. Tente novamente.");
  }
  redirect(`/admin/workspaces/${encodeURIComponent(result.data.id)}`); 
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
  redirect(`/admin/workspaces/${encodeURIComponent(workspaceId)}`);
}

export async function validateDraft(workspaceId: string, revision: number, contentJson: string) {
  const content = parseContent(contentJson);
  const saved = await updateWorkspace(workspaceId, revision, content);
  if (saved.status !== "ok") return saved;
  return validateWorkspace(workspaceId);
}

export async function validateSavedWorkspace(workspaceId: string) {
  if (!/^[0-9a-f-]{36}$/i.test(workspaceId)) {
    return { status: "not_found" } as const;
  }
  return validateWorkspace(workspaceId);
}

export async function publishDraft(workspaceId: string, revision: number, contentJson: string) {
  const content = parseContent(contentJson);
  const saved = await updateWorkspace(workspaceId, revision, content);
  if (saved.status !== "ok") return saved;
  return publishWorkspace(workspaceId);
}

function parseContent(serialized: string): JsonObject {
  const parsed: unknown = JSON.parse(serialized);
  if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) throw new Error("Conteúdo do workspace inválido.");
  return parsed as JsonObject;
}
