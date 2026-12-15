import { Suspense } from "react";
import Link from "next/link";
import { listCatalogingProfiles } from "@/lib/cataloging-profiles/service";
import { NewWorkspaceForm } from "@/components/admin/workspaces/new/NewWorkspaceForm";
import { listTemplates } from "@/lib/templates/service";

async function Profiles() {
  const result = await listCatalogingProfiles({ entityType: "work" });
  if (result.status !== "ok") return <div>Não foi possível carregar os perfis de catalogação.{" "}
    <form action="/admin/workspaces/new" method="get"><button className="underline">Recarregar perfis</button></form>
  </div>;
  const profiles = result.data.items.filter(profile => profile.entity_type === "work");
  if (!profiles.length) return <p>Não há perfis de obra disponíveis.</p>;
  return <NewWorkspaceForm profiles={profiles} />;
}

async function Templates() {
  const result = await listTemplates();
  if (result.status !== "ok") return <div>Não foi possível carregar os templates.{" "}
    <form action="/admin/workspaces/new" method="get"><button className="underline">Recarregar templates</button></form>
  </div>;
  const templates = result.data;
  if (!templates.length) return <p>Não há templates disponíveis.</p>;
  return (
    <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
      {templates.map((template) => (
        <Link key={template} href={`/admin/workspaces/new?template=${template}`} className="no-underline">
          <article
            
            className="rounded-xl border border-default bg-neutral-primary-soft p-5 shadow-sm"
          >
            <h2 className="font-semibold text-heading">{template}</h2>
          </article>
        </Link>

      ))}
    </div>
  );
}



export default function NewWorkspacePage() {
  return (
    <main className="space-y-4 p-4 sm:p-6">
      <h1 className="text-2xl font-semibold">Templates</h1>
      <Suspense fallback={<p>Carregando templates…</p>}><Templates /></Suspense>
      <Link className="underline" href="/admin/workspaces">Cancelar</Link>
    </main>
  );
}
