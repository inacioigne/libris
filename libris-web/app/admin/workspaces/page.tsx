import Link from "next/link";
import { Suspense } from "react";
import { listWorkspaces, type WorkspaceList } from "@/lib/workspaces/service";
import { CardWorkspace } from "@/components/admin/workspaces/cardWorkspace";

const workspacePath = "/admin/workspaces";
const dateFormat = new Intl.DateTimeFormat("pt-BR", {
  dateStyle: "short",
  timeStyle: "short",
  timeZone: "America/Manaus",
});
const stateLabels: Record<string, string> = { open: "Em edição", published: "Publicado" };

export default function Workspaces({ searchParams }: PageProps<"/admin/workspaces">) {
  return (
    <main className="space-y-4 p-4 sm:p-6">
      <h1 className="text-2xl font-semibold">Minhas catalogações</h1>
      {/* Card Test */}
      <CardWorkspace />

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
      {result.status === "ok" && <WorkspaceTable {...result.data} />}
    </>
  );
}

function WorkspaceTable({
  items,
  total,
  limit,
  offset,
}: WorkspaceList) {
  return (
    <>
      {items.length === 0 ? (
        <p>{total === 0 ? "Nenhuma catalogação encontrada." : "Nenhuma catalogação nesta página."}</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b">
                <th scope="col" className="p-3">ID</th>
                <th scope="col" className="p-3">Título</th>
                <th scope="col" className="p-3">Status</th>
                <th scope="col" className="p-3">Revisão</th>
                <th scope="col" className="p-3">Última atualização (Manaus)</th>
              </tr>
            </thead>
            <tbody>
              {items.map((item) => (
                <tr className="border-b" key={item.id}>
                  <td className="p-3 font-mono">{item.id}</td>
                  <td className="p-3">{item.title ?? "Sem título"}</td>
                  <td className="p-3">{stateLabels[item.state] ?? item.state}</td>
                  <td className="p-3">{item.revision}</td>
                  <td className="whitespace-nowrap p-3">
                    <time dateTime={item.updated_at}>{dateFormat.format(new Date(item.updated_at))}</time>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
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
