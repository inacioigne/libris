import Link from "next/link";
import { CatalogingForm } from "@/components/admin/cataloging/CatalogingForm";
import { Suspense } from "react";
import { getTemplate } from "@/lib/templates/service";
import { getProfileVersion } from "@/lib/profiles/service";
import { resolveTemplate } from "@/lib/templates/resolve";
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
  const template = await getTemplate(workspace.data.template?.id ?? "monograph", workspace.data.template?.version);
  const templateProfileId = template.status === "ok"
    ? template.data.profile_id ?? template.data.profile?.id
    : undefined;
  const templateProfileVersion = template.status === "ok"
    ? template.data.profile_version ?? template.data.profile?.version
    : undefined;
  if (template.status !== "ok" || templateProfileId !== binding.profile_id ||
    templateProfileVersion !== binding.profile_version) {
    return <p>Não foi possível carregar o template vinculado à catalogação.</p>;
  }
  const profile = await getProfileVersion(binding.profile_id, binding.profile_version);
  if (profile.status !== "ok") return <p>Não foi possível carregar o perfil desta catalogação.</p>;
  const form = resolveTemplate(template.data, profile.data);

  return (
    <section className="space-y-3 rounded-xl border border-default bg-neutral-primary-soft p-5">
      <h2 className="text-lg font-semibold">{template.data.name}</h2>
      <p>Template {template.data.id} · Revisão da catalogação: {workspace.data.revision}</p>
      <CatalogingForm key={workspaceId + ":" + workspace.data.revision} template={template.data} form={form}
        content={workspace.data.content} workspaceId={workspaceId} revision={workspace.data.revision} valid={workspace.data.valid}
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
