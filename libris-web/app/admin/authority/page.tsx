import Form from "next/form";
import Link from "next/link";
import { AgentProblem, AgentStatusBadge, buttonClass } from "@/components/admin/authorities/AgentUI";
import { agentSearchHref, agentSearchQuery, agentTemplateVersion, agentTypes, authorityPath } from "@/lib/authorities/admin";
import { adminAgentFailure } from "@/lib/authorities/errors";
import { authorityClass } from "@/lib/authorities/references";
import { searchAgents } from "@/lib/authorities/service";

const inputClass = "block w-full rounded-lg border border-default p-2";

export default async function AuthoritiesPage({ searchParams }: PageProps<"/admin/authority">) {
  const { params, scheme, identifier, incompleteIdentifier } = agentSearchQuery(await searchParams);
  const result = incompleteIdentifier ? undefined : await searchAgents(params);
  const href = agentSearchHref(params);
  const types = Object.values(agentTypes);
  const data = result?.status === "ok" ? result.data : undefined;

  return <main className="space-y-5">
    <header className="flex flex-wrap items-center justify-between gap-3">
      <h1 className="text-2xl font-semibold">Autoridades</h1>
      <Link className={buttonClass} href={authorityPath + "/new"}>Nova autoridade</Link>
    </header>
    <Form key={href + scheme + identifier} action={authorityPath} className="grid gap-4 rounded-xl border border-default p-4 sm:grid-cols-2 lg:grid-cols-3">
      <label>Nome, forma variante ou identificador
        <input className={inputClass} name="q" type="search" defaultValue={params.q} maxLength={300} />
      </label>
      <label>Tipo
        <select className={inputClass} name="class_uri" defaultValue={params.class_uri ?? ""}>
          <option value="">Todos os tipos</option>
          {params.class_uri && !types.some(type => type.classUri === params.class_uri) &&
            <option value={params.class_uri}>{params.class_uri}</option>}
          {types.map(type => <option key={type.classUri} value={type.classUri}>{type.label}</option>)}
        </select>
      </label>
      <label>Situação
        <select className={inputClass} name="status" defaultValue={params.status}>
          <option value="all">Todos os estados</option><option value="active">Ativas</option><option value="inactive">Inativas</option>
        </select>
      </label>
      <label>Profile
        <select className={inputClass} name="profile_id" defaultValue={params.profile_id ?? ""}>
          <option value="">Todos os profiles</option>
          {params.profile_id && !types.some(type => type.profile === params.profile_id) &&
            <option value={params.profile_id}>{params.profile_id}</option>}
          {types.map(type => <option key={type.profile}>{type.profile}</option>)}
        </select>
      </label>
      <label>Esquema do identificador<input className={inputClass} name="scheme" defaultValue={scheme} /></label>
      <label>Identificador exato<input className={inputClass} name="identifier" defaultValue={identifier} /></label>
      <input type="hidden" name="limit" value={params.limit} />
      <div className="flex items-center gap-4 sm:col-span-2">
        <button type="submit" className={buttonClass}>Pesquisar</button>
        <Link className="underline" href={authorityPath}>Limpar filtros</Link>
      </div>
    </Form>

    {incompleteIdentifier && <AgentProblem error="Informe o esquema e o identificador exato juntos." returnTo={href} />}
    {result && result.status !== "ok" && <AgentProblem {...adminAgentFailure(result)} returnTo={href} />}
    {data && <>
      <p role="status">{data.total} {data.total === 1 ? "registro encontrado" : "registros encontrados"}</p>
      {data.items.length === 0 ? <p>Nenhuma autoridade nesta página.</p> :
        <div className="overflow-x-auto rounded-xl border border-default">
          <table className="w-full text-left text-sm">
            <thead><tr className="border-b border-default">
              {["Nome autorizado", "Tipo", "Correspondência", "Situação", "Revisão", "Ações"].map(label =>
                <th scope="col" className="p-3" key={label}>{label}</th>)}
            </tr></thead>
            <tbody>{data.items.map(agent => {
              const path = authorityPath + "/" + agent.id;
              const edit = agent.status === "active" && agentTemplateVersion(agent.profile_id, agent.profile_version, agent.class_uri);
              return <tr className="border-b border-default last:border-b-0" key={agent.id}>
                <th scope="row" className="p-3 font-medium">{agent.preferred_label}</th>
                <td className="p-3">{authorityClass(agent.class_uri)}</td>
                <td className="p-3">{agent.matched_identifier ? agent.matched_identifier.scheme + ": " + agent.matched_identifier.value : agent.matched_label ?? "—"}</td>
                <td className="p-3"><AgentStatusBadge status={agent.status} /></td>
                <td className="p-3">{agent.current_revision}</td>
                <td className="p-3"><div className="flex gap-3">
                  <Link className="underline" href={path} aria-label={"Visualizar " + agent.preferred_label}>Visualizar</Link>
                  {edit && <Link className="underline" href={path + "/edit"} aria-label={"Editar " + agent.preferred_label}>Editar</Link>}
                </div></td>
              </tr>;
            })}</tbody>
          </table>
        </div>}
      <nav aria-label="Paginação de autoridades" className="flex flex-wrap items-center gap-4">
        {data.offset > 0 && <Link className="underline" href={agentSearchHref({ ...params, offset: Math.max(0, data.offset - data.limit) })}>Anterior</Link>}
        {data.items.length > 0 && <span>{data.offset + 1}–{data.offset + data.items.length} de {data.total}</span>}
        {data.offset + data.limit < data.total && <Link className="underline" href={agentSearchHref({ ...params, offset: data.offset + data.limit })}>Próxima</Link>}
      </nav>
    </>}
  </main>;
}
