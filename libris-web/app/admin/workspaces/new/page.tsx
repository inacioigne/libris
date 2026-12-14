import { Suspense } from "react";
import Link from "next/link";
import { listCatalogingProfiles } from "@/lib/cataloging-profiles/service";
import { NewWorkspaceForm } from "@/components/admin/workspaces/new/NewWorkspaceForm";

async function Profiles() {
  const result = await listCatalogingProfiles({ entityType: "work" });
  if (result.status !== "ok") return <div>Não foi possível carregar os perfis de catalogação.{" "}
    <form action="/admin/workspaces/new" method="get"><button className="underline">Recarregar perfis</button></form>
  </div>;
  const profiles = result.data.items.filter(profile => profile.entity_type === "work");
  if (!profiles.length) return <p>Não há perfis de obra disponíveis.</p>;
  return <NewWorkspaceForm profiles={profiles} />;
}

export default function NewWorkspacePage() {
  return (
    <main className="space-y-4 p-4 sm:p-6">
      <h1 className="text-2xl font-semibold">Templates</h1>
      <Suspense fallback={<p>Carregando perfis de catalogação…</p>}><Profiles /></Suspense>
      <Link className="underline" href="/admin/workspaces">Cancelar</Link>
    </main>
  );
}
