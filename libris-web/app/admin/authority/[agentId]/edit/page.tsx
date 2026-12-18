import Link from "next/link";
import { AgentForm } from "@/components/admin/authorities/AgentForm";
import { AgentProblem, AuthorityBack } from "@/components/admin/authorities/AgentUI";
import { authorityPath } from "@/lib/authorities/admin";
import { loadAgentForm } from "@/lib/authorities/admin-forms";
import { adminAgentFailure } from "@/lib/authorities/errors";
import { getAgent } from "@/lib/authorities/service";

export default function EditAgentPage({ params }: PageProps<"/admin/authority/[agentId]/edit">) {
  return <Suspense fallback={<p role="status">Carregando formulário de edição…</p>}>
    <EditAgentContent params={params} />
  </Suspense>;
}

async function EditAgentContent({ params }: Pick<PageProps<"/admin/authority/[agentId]/edit">, "params">) {
  const { agentId } = await params;
  const path = authorityPath + "/" + encodeURIComponent(agentId);
  const returnTo = path + "/edit";
  const response = await getAgent(agentId);
  if (response.status !== "ok") return <main className="space-y-4"><AuthorityBack />
    <AgentProblem {...adminAgentFailure(response)} returnTo={returnTo} /></main>;
  const agent = response.data;
  const unavailable = agent.status !== "active" ? "Autoridades inativas não podem ser editadas."
    : !agent.profile_id || !agent.profile_version ? "Autoridades legadas sem profile não podem ser editadas."
      : !response.etag ? "A API não retornou o ETag necessário para editar esta autoridade." : undefined;
  const result = !unavailable && agent.profile_id && agent.profile_version
    ? await loadAgentForm(agent.profile_id, agent.profile_version, agent.class_uri) : undefined;

  return <main className="space-y-5">
    <Link className="underline" href={path}>Voltar para detalhes</Link>
    <h1 className="text-2xl font-semibold">Editar: {agent.data.preferred_label}</h1>
    {result?.form && response.etag ?
      <AgentForm key={response.etag} mode="edit" form={result.form} initial={agent.data}
        returnTo={returnTo} target={{ id: agent.id, etag: response.etag }} /> :
      <AgentProblem error={unavailable ?? result?.error ?? "Edição indisponível."} code={result?.code} returnTo={returnTo} />}
  </main>;
}
import { Suspense } from "react";
