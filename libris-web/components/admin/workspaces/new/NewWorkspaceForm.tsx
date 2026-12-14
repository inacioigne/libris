"use client";

import { useActionState, useState } from "react";
import Link from "next/link";
import { createWorkspaceAction } from "@/app/admin/workspaces/new/actions";
import type { CatalogingProfileSummary } from "@/lib/cataloging-profiles/types";

export function NewWorkspaceForm({ profiles }: { profiles: CatalogingProfileSummary[] }) {
  const [id, setId] = useState(profiles.length === 1 ? profiles[0].id : "");
  const selected = profiles.find(profile => profile.id === id);
  const [state, action, pending] = useActionState(createWorkspaceAction, { message: "" });
  return (
    <form action={action} className="space-y-4">
      <fieldset disabled={pending}>
        <legend className="mb-3 font-semibold">Perfil de obra</legend>
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {profiles.map(profile => (
            <label key={profile.id} className="flex cursor-pointer items-start gap-3 rounded-xl border border-default bg-neutral-primary-soft p-5 shadow-sm has-checked:border-blue-600 has-checked:ring-1 has-checked:ring-blue-600">
              <input type="radio" name="profile_id" required value={profile.id}
                checked={id === profile.id} onChange={() => setId(profile.id)} className="mt-1" />
              <span>
                <span className="block font-semibold text-heading">{profile.label}</span>
                <span className="text-sm text-body">Versão recomendada: {profile.recommended_version}</span>
              </span>
            </label>
          ))}
        </div>
      </fieldset>
      <input type="hidden" name="profile_version" value={selected?.recommended_version ?? ""} />
      {state.message && <p role="alert">{state.message}{" "}
        {state.recovery === "refresh" && <button type="button" className="underline" onClick={() => location.reload()}>Recarregar perfis</button>}
        {state.recovery === "check" && <Link className="underline" href="/admin/workspaces">Minhas catalogações</Link>}
      </p>}
      <button className="rounded border px-4 py-2 disabled:opacity-50" disabled={!selected || pending}>Iniciar catalogação</button>
    </form>
  );
}
