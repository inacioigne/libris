import Link from "next/link";
import { Suspense } from "react";
import { listWorkspaces, resolveWorkspaceAgents, type WorkspaceList } from "@/lib/workspaces/service";
import { CardWorkspace } from "@/components/admin/workspaces/cardWorkspace";

const workspacePath = "/admin/workspaces";
export default function Workspaces({ searchParams }: PageProps<"/admin/workspaces">) {
  return (
    <main className="space-y-4 p-4 sm:p-6">
      <h1 className="text-2xl font-semibold">Minhas catalogações</h1>
      <Suspense fallback={<p>Carregando catalogações…</p>}>
        <WorkspaceResults searchParams={searchParams} />
      </Suspense>
    </main>
  );
}

async function WorkspaceResults({
  searchParams,
}: Pick<PageProps<"/admin/workspaces">, "searchParams">) {
  const { offset: queryOffset } = await searchParams;
  const requestedOffset = typeof queryOffset === "string" ? Number(queryOffset) : 0;
  const offset = Number.isSafeInteger(requestedOffset) && requestedOffset >= 0 ? requestedOffset : 0;
  const result = await listWorkspaces({ limit: 20, offset });

  return (
    <>
      {result.status === "unauthenticated" && (
        <p>
          <a className="underline" href="/api/auth/login?returnTo=%2Fadmin%2Fworkspaces">
            Entre novamente
          </a>{" "}
          para carregar suas catalogações.
        </p>
      )}
      {result.status === "error" && <p>Não foi possível carregar as catalogações.</p>}
      {result.status === "ok" && <WorkspaceTable data={result.data} />}
    </>
  );
}

async function WorkspaceTable({ data }: { data: WorkspaceList }) {
  const { items, total, limit, offset } = data;
  const resolutions = await resolveWorkspaceAgents(items.flatMap(item => item.authors));
  return (
    <>
      {items.length === 0 ? (
        <p>{total === 0 ? "Nenhuma catalogação encontrada." : "Nenhuma catalogação nesta página."}</p>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {
          items.map((item) => 
          <CardWorkspace 
          key={item.id} 
          workspace={{ ...item, resolvedAuthors: item.authors.map(id => resolutions.get(id.toLowerCase())) }} />)
          }
        </div>
      )}

      {(offset > 0 || offset + limit < total) && (
        <nav aria-label="Paginação de catalogações" className="flex gap-4">
          {offset > 0 && (
            <Link className="underline" href={`${workspacePath}?offset=${Math.max(0, offset - limit)}`}>
              Anterior
            </Link>
          )}
          {offset + limit < total && (
            <Link className="underline" href={`${workspacePath}?offset=${offset + limit}`}>
              Próxima
            </Link>
          )}
        </nav>
      )}
    </>
  );
}
