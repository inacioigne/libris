"use server";

import { redirect } from "next/navigation";
import { createWorkspaceFromTemplate } from "@/lib/workspaces/service";

export type CreationState = { message: string; recovery?: "refresh" | "check" };

function field(form: FormData, name: string) {
  const values = form.getAll(name);
  const value = values[0];
  return values.length === 1 && typeof value === "string" && value.trim() && value.trim() === value
    ? value : null;
}

export async function createWorkspaceAction(_: CreationState, form: FormData): Promise<CreationState> {
  const id = field(form, "template_id");
  if (!id) return { message: "Selecione um template válido.", recovery: "refresh" };

  const result = await createWorkspaceFromTemplate(id);
  if (result.status === "ok") redirect(`/admin/workspaces/${result.data.id}/edit`);
  if (result.status === "unauthenticated") redirect("/api/auth/login?returnTo=%2Fadmin%2Fworkspaces%2Fnew");
  if (result.status === "not_found") return { message: "Este template não está mais disponível.", recovery: "refresh" };
  if (result.status === "validation_error") return { message: "O perfil do template não está disponível." };
  return { message: "Não foi possível confirmar a criação. Confira suas catalogações antes de tentar novamente.", recovery: "check" };
}
