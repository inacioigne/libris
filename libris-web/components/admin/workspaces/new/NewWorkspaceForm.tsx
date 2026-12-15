"use client";

import { useActionState } from "react";
import Link from "next/link";
import { createWorkspaceAction } from "@/app/admin/workspaces/new/actions";

export function NewWorkspaceForm({ templates }: { templates: string[] }) {
  const [state, action, pending] = useActionState(createWorkspaceAction, { message: "" });
  return (
    <form action={action} aria-busy={pending}>
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {templates.map(template => (
          <button type="submit" key={template} name="template_id" value={template} disabled={pending}
            className="rounded-xl border border-default bg-neutral-primary-soft p-5 text-left font-semibold capitalize shadow-sm disabled:opacity-60">
            {template}
          </button>
        ))}
      </div>
      {pending && <p role="status">Criando catalogação…</p>}
      {state.message && <p role="alert">{state.message}{" "}
        {state.recovery === "refresh" && <a href="/admin/workspaces/new">Atualizar lista</a>}
        {state.recovery === "check" && <Link href="/admin/workspaces">Minhas catalogações</Link>}
      </p>}
    </form>
  );
}
