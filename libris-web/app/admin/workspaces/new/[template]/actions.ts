"use server";

import { redirect } from "next/navigation";
import { createWorkspace } from "@/lib/workspaces/service";

export async function saveDraft(formData: FormData) {
  const profileId = formData.get("profile_id");
  const profileVersion = formData.get("profile_version");
  if (typeof profileId !== "string" || typeof profileVersion !== "string") {
    throw new Error("Perfil bibliográfico inválido.");
  }

  const mainTitle = formData.get("mainTitle");
  const subtitle = formData.get("subtitle");
  const title: Record<string, string> = {};
  if (typeof mainTitle === "string" && mainTitle.trim()) title.main_title = mainTitle;
  if (typeof subtitle === "string" && subtitle.trim()) title.subtitle = subtitle;

  const result = await createWorkspace({
    content: Object.keys(title).length ? { title } : {},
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
