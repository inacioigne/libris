import Link from "next/link";
import { CataloguingForm } from "@/components/admin/forms/cataloguingForm";
import { Suspense } from "react";
import { getTemplate } from "@/lib/templates/service";
import { getWorkspace } from "@/lib/workspaces/service";

type EditProps = { params: Promise<{ workspaceId: string }> };

async function WorkspaceContent({ params }: EditProps) {
  const { workspaceId } = await params;
  const workspace = await getWorkspace(workspaceId);
  if (workspace.status === "unauthenticated") {
    const returnTo = `/admin/workspaces/${workspaceId}/edit`;
    return <p>Sessão expirada. <a href={`/api/auth/login?returnTo=${encodeURIComponent(returnTo)}`}>Entrar novamente</a></p>;
  }
  if (workspace.status !== "ok") return <p>Catalogação indisponível.</p>;

  const binding = workspace.data.profiles.find(profile => profile.entity_key === "$");
  if (!binding) return <p>A catalogação não tem um perfil de obra vinculado.</p>;
  const template = await getTemplate("monograph");
  if (template.status !== "ok" || template.data.profile_id !== binding.profile_id ||
      template.data.profile_version !== binding.profile_version) {
    return <p>Não foi possível carregar o template vinculado à catalogação.</p>;
  }

  return (
    <section className="space-y-3 rounded-xl border border-default bg-neutral-primary-soft p-5">
      <h2 className="text-lg font-semibold">{template.data.name}</h2>
      <p>Template {template.data.id} · Revisão da catalogação: {workspace.data.revision}</p>
      <CataloguingForm key={workspaceId + ":" + workspace.data.revision} template={template.data}
        content={workspace.data.content} workspaceId={workspaceId} revision={workspace.data.revision}
        readOnly={workspace.data.state !== "open"} />
    </section>
  );
}

export default function EditWorkspacePage({ params }: EditProps) {
  return (
    <main className="space-y-4 p-4 sm:p-6">
      <h1 className="text-2xl font-semibold">Editar catalogação</h1>
      <Suspense fallback={<p>Carregando catalogação…</p>}>
        <WorkspaceContent params={params} />
      </Suspense>
      <Link href="/admin/workspaces" className="underline">Minhas catalogações</Link>
    </main>
  );
}
