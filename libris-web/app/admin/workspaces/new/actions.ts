"use server";

import { redirect } from "next/navigation";
import { listCatalogingProfiles } from "@/lib/cataloging-profiles/service";
import { createWorkspace } from "@/lib/workspaces/service";

export type CreationState = { message: string; recovery?: "refresh" | "check" };

function field(form: FormData, name: string) {
  const values = form.getAll(name);
  const value = values[0];
  return values.length === 1 && typeof value === "string" && value.trim() && value.trim() === value
    ? value : null;
}

export async function createWorkspaceAction(_: CreationState, form: FormData): Promise<CreationState> {
  const id = field(form, "profile_id");
  const version = field(form, "profile_version");
  const invalid = { message: "Atualize a seleção do perfil e confirme a versão recomendada.", recovery: "refresh" } as const;
  if (!id || !version) return invalid;

  const profiles = await listCatalogingProfiles({ entityType: "work" });
  if (profiles.status !== "ok") return { message: "Não foi possível conferir os perfis. Tente novamente." };
  const profile = profiles.data.items.find(p =>
    p.entity_type === "work" && p.id === id && p.recommended_version === version);
  if (!profile) return invalid;

  const result = await createWorkspace({
    content: {},
    profiles: [{ entity_key: "$", profile_id: profile.id, profile_version: profile.recommended_version }],
  });
  if (result.status === "ok") redirect(`/admin/workspaces/${result.data.id}/edit`);
  if (result.status === "unauthenticated") redirect("/api/auth/login?returnTo=%2Fadmin%2Fworkspaces%2Fnew");
  if (result.status === "validation_error") return invalid;
  return { message: "Não foi possível confirmar a criação. Confira suas catalogações antes de tentar novamente.", recovery: "check" };
}
