import Link from "next/link";
import { CgDetailsMore } from "react-icons/cg";
import { MdDeleteOutline } from "react-icons/md";
import { RiFileEditLine } from "react-icons/ri";
import type { PresentedAgent } from "@/lib/workspaces/service";

export type WorkspaceCardData = {
  id: string;
  state: string;
  revision: number;
  title: string | null;
  authors: string[];
  updated_at: string;
  resolvedAuthors?: (PresentedAgent | undefined)[];
};

const dateFormat = new Intl.DateTimeFormat("pt-BR", {
  dateStyle: "short",
  timeStyle: "short",
  timeZone: "America/Manaus",
});

const stateLabels: Record<string, string> = { open: "Em edição", published: "Publicado" };

export function CardWorkspace({ workspace }: { workspace: WorkspaceCardData }) {
  const stateLabel = stateLabels[workspace.state] ?? workspace.state;
  const isPublished = workspace.state === "published";

  return (
    <article className="flex h-full flex-col justify-between rounded-xl border border-default bg-neutral-primary-soft p-5 shadow-sm transition-shadow hover:shadow-md">
      <div>
        <div className="mb-3 flex items-start justify-between gap-3">
          <h2 className="line-clamp-2 text-lg font-semibold text-heading">
            {workspace.title ?? "Sem título"}
          </h2>
          <span
            className={`shrink-0 rounded-full px-2.5 py-1 text-xs font-medium ${
              isPublished
                ? "bg-green-100 text-green-800 dark:bg-green-900/40 dark:text-green-300"
                : "bg-blue-100 text-blue-800 dark:bg-blue-900/40 dark:text-blue-300"
            }`}
          >
            {stateLabel}
          </span>
        </div>
        <p className="mb-4 text-sm text-body">
          {workspace.authors.length === 0 ? "Autores não informados" : (
            <>
              Agentes vinculados: {workspace.authors.map((id, index) => {
                const agent = workspace.resolvedAuthors?.[index];
                const label = agent?.resolution === "resolved" ? agent.preferred_label :
                  agent?.resolution === "missing" ? "Autoridade não encontrada" :
                  agent?.resolution === "invalid" ? "Referência inválida" : "Não foi possível resolver o nome";
                return (
                  <span key={`${id}:${index}`}>
                    {index > 0 && ", "}{label}
                    {agent?.status === "inactive" && <small className="ml-1 text-xs">(inativa)</small>}
                  </span>
                );
              })}
            </>
          )}
        </p>
        <dl className="grid grid-cols-2 gap-2 border-t border-default pt-3 text-sm">
          <div>
            <dt className="text-xs text-body">Revisão</dt>
            <dd className="font-medium text-heading">{workspace.revision}</dd>
          </div>
          <div>
            <dt className="text-xs text-body">Atualizado</dt>
            <dd className="font-medium text-heading">
              <time dateTime={workspace.updated_at}>
                {dateFormat.format(new Date(workspace.updated_at))}
              </time>
            </dd>
          </div>
        </dl>
      </div>

      <div className="mt-5 flex flex-wrap gap-2">
        <Link
          href={`/admin/workspaces/${encodeURIComponent(workspace.id)}`}
          className="inline-flex items-center gap-2 rounded-lg border border-default-medium bg-neutral-secondary-medium px-3 py-2 text-sm font-medium text-body hover:bg-neutral-tertiary-medium hover:text-heading focus:outline-none focus:ring-4 focus:ring-neutral-tertiary"
        >
          <CgDetailsMore className="text-lg" aria-hidden="true" />
          Detalhes
        </Link>
        <Link
          href={`/admin/workspaces/${encodeURIComponent(workspace.id)}/edit`}
          className="inline-flex items-center gap-2 rounded-lg border border-default-medium bg-neutral-secondary-medium px-3 py-2 text-sm font-medium text-body hover:bg-neutral-tertiary-medium hover:text-heading focus:outline-none focus:ring-4 focus:ring-neutral-tertiary"
        >
          <RiFileEditLine className="text-lg" aria-hidden="true" />
          Editar
        </Link>
        <button
          type="button"
          aria-label={`Excluir ${workspace.title ?? "workspace sem título"}`}
          className="inline-flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm font-medium text-red-700 hover:bg-red-100 focus:outline-none focus:ring-4 focus:ring-red-100 dark:border-red-900/50 dark:bg-red-950/30 dark:text-red-300 dark:hover:bg-red-950/50 dark:focus:ring-red-900/40"
        >
          <MdDeleteOutline className="text-lg" aria-hidden="true" />
          Excluir
        </button>
      </div>
    </article>
  );
}
