import Link from "next/link";
import { ProfileForm } from "@/components/admin/workspaces/ProfileForm";
import { formSections } from "@/lib/cataloging-profiles/form";
import { Suspense } from "react";
import { getCatalogingProfileVersion } from "@/lib/cataloging-profiles/service";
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
  const profile = await getCatalogingProfileVersion(binding.profile_id, binding.profile_version);
  if (profile.status !== "ok" || profile.data.entity_type !== "work" ||
      profile.data.id !== binding.profile_id || profile.data.version !== binding.profile_version || !formSections(profile.data.sections)) {
    return <p>Não foi possível carregar a versão do perfil vinculada à catalogação.</p>;
  }

  return (
    <section className="space-y-3 rounded-xl border border-default bg-neutral-primary-soft p-5">
      <h2 className="text-lg font-semibold">{profile.data.label}</h2>
      <p>Versão do perfil: {profile.data.version} · Revisão da catalogação: {workspace.data.revision}</p>
      <ProfileForm key={workspaceId + ":" + workspace.data.revision} sections={profile.data.sections}
        initial={workspace.data.content} readOnly={workspace.data.state !== "open"} />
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
