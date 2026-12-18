import Link from "next/link";
import { AgentForm } from "@/components/admin/authorities/AgentForm";
import { AgentProblem, AgentStatusBadge, AuthorityBack, buttonClass } from "@/components/admin/authorities/AgentUI";
import { authorityPath } from "@/lib/authorities/admin";
import { loadAgentForm } from "@/lib/authorities/admin-forms";
import { adminAgentFailure } from "@/lib/authorities/errors";
import { authorityClass } from "@/lib/authorities/references";
import { getAgent } from "@/lib/authorities/service";

const dateFormat = new Intl.DateTimeFormat("pt-BR", { dateStyle: "short", timeStyle: "short", timeZone: "America/Manaus" });
function formattedDate(value: string) {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : dateFormat.format(date);
}

export default function AgentDetailsPage({ params }: PageProps<"/admin/authority/[agentId]">) {
  return <Suspense fallback={<p role="status">Carregando detalhes da autoridade…</p>}>
    <AgentDetailsContent params={params} />
  </Suspense>;
}

async function AgentDetailsContent({ params }: Pick<PageProps<"/admin/authority/[agentId]">, "params">) {
  const { agentId } = await params;
  const path = authorityPath + "/" + encodeURIComponent(agentId);
  const response = await getAgent(agentId);
  if (response.status !== "ok") return <main className="space-y-4"><AuthorityBack />
    <AgentProblem {...adminAgentFailure(response)} returnTo={path} /></main>;
  const agent = response.data;
  const schema = agent.profile_id && agent.profile_version
    ? await loadAgentForm(agent.profile_id, agent.profile_version, agent.class_uri) : undefined;
  const metadata = [
    ["UUID", agent.id], ["Profile", agent.profile_id], ["Versão do profile", agent.profile_version],
    ["Criação", formattedDate(agent.created_at)], ["Última atualização", formattedDate(agent.updated_at)],
  ];

  return <main className="space-y-5">
    <AuthorityBack />
    <header className="flex flex-wrap justify-between gap-4">
      <div className="space-y-2">
        <h1 className="text-2xl font-semibold">{agent.data.preferred_label}</h1>
        <p>{authorityClass(agent.class_uri)} · <AgentStatusBadge status={agent.status} /> · Revisão {agent.current_revision}</p>
      </div>
      {agent.status === "active" && response.etag && schema?.form &&
        <Link className={buttonClass + " self-start"} href={path + "/edit"}>Editar autoridade</Link>}
    </header>
    {schema?.form ? <AgentForm key={agent.current_revision} form={schema.form} mode="readOnly" initial={agent.data} returnTo={path} /> :
      <section className="space-y-3 rounded-xl border border-default p-5">
        <h2 className="text-lg font-semibold">Dados descritivos</h2>
        <p>{schema?.error ?? "Autoridade legada sem profile vinculado."}</p>
        <pre className="whitespace-pre-wrap break-words text-sm">{JSON.stringify(agent.data, null, 2)}</pre>
      </section>}
    <section className="space-y-3 rounded-xl border border-default p-5">
      <h2 className="text-lg font-semibold">Metadados administrativos</h2>
      <dl className="grid gap-3 sm:grid-cols-2">
        {metadata.filter(([, value]) => value != null).map(([label, value]) => <div key={label} className="min-w-0">
          <dt className="font-medium">{label}</dt><dd className="break-words">{value}</dd>
        </div>)}
      </dl>
    </section>
  </main>;
}
import { Suspense } from "react";
