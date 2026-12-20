import { DeleteWorkspaceButton } from "@/components/admin/workspaces/DeleteWorkspaceButton";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Suspense } from "react";
import { CatalogingForm } from "@/components/admin/cataloging/CatalogingForm";
import { getTemplate } from "@/lib/templates/service";
import { getProfileVersion } from "@/lib/profiles/service";
import { resolveTemplate } from "@/lib/templates/resolve";
import { getWorkspace } from "@/lib/workspaces/service";
import { ValidateWorkspaceButton } from "@/components/admin/workspaces/ValidateWorkspaceButton";
import { PublishWorkspaceButton } from "@/components/admin/workspaces/PublishWorkspaceButton";

type PageProps = { params: Promise<{ workspaceId: string }> };
const stateLabels: Record<string, string> = { open: "Em edição", published: "Publicado" };

export default function WorkspaceDetailsPage({ params }: PageProps) {
  return <main className="space-y-4 p-4 sm:p-6"><Suspense fallback={<p>Carregando catalogação…</p>}><WorkspaceDetails params={params} /></Suspense><Link href="/admin/workspaces" className="underline">Minhas catalogações</Link></main>;
}

async function WorkspaceDetails({ params }: PageProps) {
  const { workspaceId } = await params;
  const result = await getWorkspace(workspaceId);
  if (result.status === "not_found" || result.status === "forbidden") notFound();
  if (result.status === "unauthenticated") return <p>Sessão expirada. <a className="underline" href={`/api/auth/login?returnTo=${encodeURIComponent(`/admin/workspaces/${workspaceId}`)}`}>Entrar novamente</a>.</p>;
  if (result.status !== "ok") return <p>Não foi possível carregar a catalogação.</p>;
  const workspace = result.data;
  const binding = workspace.profiles.find(profile => profile.entity_key === "$");
  if (!binding || !workspace.template) return <p>A catalogação não possui template e perfil vinculados.</p>;
  const [template, profile] = await Promise.all([
    getTemplate(workspace.template.id, workspace.template.version),
    getProfileVersion(binding.profile_id, binding.profile_version),
  ]);
  if (template.status !== "ok" || profile.status !== "ok") return <p>Não foi possível carregar o template ou perfil desta catalogação.</p>;
  const form = resolveTemplate(template.data, profile.data);
  return (
    <section className="space-y-5 rounded-xl border border-default bg-neutral-primary-soft p-5 shadow-sm">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold">{template.data.name ?? template.data.id}</h1>
          <p>Template {workspace.template.id} · Revisão {workspace.revision}</p>
          {
            workspace.state === 'open' &&
            <div className="flex gap-2 mt-1">
              <span className="rounded bg-blue-100 border border-blue-200 text-xs font-medium text-blue-800 dark:bg-blue-900/40 dark:text-blue-300 px-1.5 py-0.5 ">
                Em edição
              </span>
              {
                workspace.valid === false ?
                  <span className="rounded border border-amber-200 bg-amber-100 px-1.5 py-0.5 text-xs font-medium text-amber-800 dark:border-amber-800 dark:bg-amber-900/40 dark:text-amber-300">
                    Validação pendente
                  </span> :
                  <span className="rounded border border-green-200 bg-green-100 px-1.5 py-0.5 text-xs font-medium text-green-800 dark:border-green-800 dark:bg-green-900/40 dark:text-green-300">
                    Validação concluída
                  </span>
              }

            </div>
          }

        </div>
        {workspace.state === "open" && <div className="flex flex-wrap items-start gap-2">
          {
            workspace.valid === false &&
            <ValidateWorkspaceButton workspaceId={workspaceId} />
          }

          <Link className="rounded-lg border border-default px-4 py-2" href={`/admin/workspaces/${encodeURIComponent(workspaceId)}/edit`}>
            Editar
          </Link>

          <DeleteWorkspaceButton workspaceId={workspaceId} redirectToList />

          <PublishWorkspaceButton
          workspaceId={workspaceId}
          valid={workspace.valid} />

        </div>}
      </header>
      <CatalogingForm key={`${workspaceId}:${workspace.revision}`} template={template.data} form={form} content={workspace.content} readOnly />
    </section>
  )

}
