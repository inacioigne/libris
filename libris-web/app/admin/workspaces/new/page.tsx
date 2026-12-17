import { Suspense } from "react";
import Link from "next/link";
import { listTemplates } from "@/lib/templates/service";

async function Templates() {
  const result = await listTemplates("work");

  if (result.status !== "ok") {
    return <div>Não foi possível carregar os templates.{" "}</div>;
  }
  const templates = result.data;
  if (!templates.length) {
    return <p>Não há templates disponíveis.</p>;
  }

  return (
    <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
      {templates.map(template => (
        <Link
          key={`${template.id}@${template.version}`}
          href={`/admin/workspaces/new/${encodeURIComponent(template.id)}`}
          prefetch={false}
          className="rounded-xl border border-default bg-neutral-primary-soft
                   p-5 text-left font-semibold capitalize shadow-sm
                   hover:shadow-md"
        >
          {template.label ?? template.name ?? template.id}
        </Link>
      ))}
    </div>
  );

}

export default function NewWorkspacePage() {
  return (
    <main className="space-y-4 p-4 sm:p-6">
      <h1 className="text-2xl font-semibold">Templates</h1>
      <Suspense fallback={<p>Carregando templates…</p>}>
      <Templates />
      </Suspense>
      {/* <Link className="underline" href="/admin/workspaces">Cancelar</Link> */}
    </main>
  );
}
