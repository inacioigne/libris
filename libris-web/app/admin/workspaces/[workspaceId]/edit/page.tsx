import Link from "next/link";
import { notFound, redirect } from "next/navigation";
import { Suspense } from "react";
import { getCatalogingProfileVersion } from "@/lib/cataloging-profiles/service";
import { getWorkspace } from "@/lib/workspaces/service";

type EditProps = { params: Promise<{ workspaceId: string }> };

async function WorkspaceContent({ params }: EditProps) {
  const { workspaceId } = await params;
  const workspace = await getWorkspace(workspaceId);
  if (workspace.status === "unauthenticated") {
    const returnTo = `/admin/workspaces/${workspaceId}/edit`;
    redirect(`/api/auth/login?returnTo=${encodeURIComponent(returnTo)}`);
  }
  if (workspace.status === "not_found") notFound();
  if (workspace.status !== "ok") return <p>Não foi possível carregar a catalogação.</p>;

  const binding = workspace.data.profiles.find(profile => profile.entity_key === "$");
  if (!binding) return <p>A catalogação não tem um perfil de obra vinculado.</p>;
  const profile = await getCatalogingProfileVersion(binding.profile_id, binding.profile_version);
  if (profile.status !== "ok" || profile.data.entity_type !== "work" ||
      profile.data.id !== binding.profile_id || profile.data.version !== binding.profile_version) {
    return <p>Não foi possível carregar a versão do perfil vinculada à catalogação.</p>;
  }

  return (
    <section className="space-y-3 rounded-xl border border-default bg-neutral-primary-soft p-5">
      <h2 className="text-lg font-semibold">{profile.data.label}</h2>
      <p>Versão do perfil: {profile.data.version} · Revisão da catalogação: {workspace.data.revision}</p>
      {Object.keys(workspace.data.content).length ? (
        <details>
          <summary>Conteúdo da catalogação</summary>
          <pre className="overflow-auto whitespace-pre-wrap">{JSON.stringify(workspace.data.content, null, 2)}</pre>
        </details>
      ) : <p>Ainda não há dados bibliográficos neste rascunho.</p>}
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
