import { Suspense } from "react";
import { AgentForm } from "@/components/admin/authorities/AgentForm";
import { AgentProblem, AuthorityBack } from "@/components/admin/authorities/AgentUI";
import { agentType, authorityPath } from "@/lib/authorities/admin";
import { loadAgentForm } from "@/lib/authorities/admin-forms";

export default function CreateAgentPage({ params }: PageProps<"/admin/authority/new/[type]">) {
  return <main className="space-y-5">
    <AuthorityBack />
    <Suspense fallback={<p role="status">Carregando formulário de autoridade…</p>}>
      <CreateAgentContent params={params} />
    </Suspense>
  </main>;
}

async function CreateAgentContent({ params }: Pick<PageProps<"/admin/authority/new/[type]">, "params">) {
  const { type } = await params;
  const config = agentType(type);
  const returnTo = authorityPath + "/new/" + encodeURIComponent(type);
  if (!config) return <AgentProblem
    error="Tipo de autoridade não suportado. Selecione Pessoa ou Organização em Nova autoridade." returnTo={returnTo} />;

  const result = await loadAgentForm(config.profile, config.current);
  return <>
    <h1 className="text-2xl font-semibold">Nova autoridade: {config.label}</h1>
    {result.form ? <AgentForm form={result.form} mode="create" returnTo={returnTo} /> :
      <AgentProblem error={result.error} code={result.code} returnTo={returnTo} />}
  </>;
}
