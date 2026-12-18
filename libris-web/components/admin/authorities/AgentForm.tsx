"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { FormProvider, useForm } from "react-hook-form";
import { saveAdminAgent } from "@/app/admin/authority/actions";
import { SectionRenderer } from "@/components/admin/cataloging/SectionRenderer";
import { authorityPath, blocksAgentWrite } from "@/lib/authorities/admin";
import { adminAgentRequest, agentIssueField } from "@/lib/authorities/admin-serialization";
import { authorityClass } from "@/lib/authorities/references";
import type { AgentDocument, AgentMatchResult } from "@/lib/authorities/types";
import { defaults } from "@/lib/forms/serialization";
import type { ResolvedForm } from "@/lib/templates/resolve";
import { AgentProblem, AgentStatusBadge, buttonClass } from "./AgentUI";

type Props = { form: ResolvedForm; returnTo: string } & (
  | { mode: "create" }
  | { mode: "readOnly"; initial: AgentDocument }
  | { mode: "edit"; initial: AgentDocument; target: { id: string; etag: string } }
);
const levels = { conflict: "Conflito", high: "Alta", possible: "Possível" };

export function AgentForm(props: Props) {
  const { form, mode, returnTo } = props;
  const router = useRouter();
  const methods = useForm({ defaultValues: defaults(form, "initial" in props ? props.initial : undefined) });
  const { subscribe } = methods;
  const reviewRef = useRef<HTMLElement>(null);
  const revision = useRef(0);
  const locked = useRef(false);
  const [busy, setBusy] = useState(false);
  const [savedId, setSavedId] = useState<string>();
  const [problem, setProblem] = useState<{ error: string; code?: string; issues?: { field: string; message: string }[] }>();
  const [review, setReview] = useState<{ data: AgentMatchResult; token: string; revision: number }>();

  useEffect(() => subscribe({
    formState: { values: true },
    callback: () => { revision.current += 1; },
  }), [subscribe]);
  useEffect(() => { if (review) reviewRef.current?.focus(); }, [review]);

  async function submit(values: Record<string, unknown>, confirm = false) {
    if (locked.current || savedId || problem?.code === "precondition_failed") return;
    const checkedRevision = revision.current;
    const token = confirm && review?.revision === checkedRevision ? review.token : undefined;
    locked.current = true;
    setBusy(true);
    setProblem(undefined);
    setReview(undefined);
    methods.clearErrors();
    try {
      const target = props.mode === "edit" ? props.target : undefined;
      const initial = props.mode === "edit" ? props.initial : undefined;
      const result = await saveAdminAgent(adminAgentRequest(form, values, initial), target, token);
      if ("error" in result && result.error) {
        setProblem(result);
        for (const issue of result.issues ?? []) {
          const name = agentIssueField(issue.field, form);
          if (name) methods.setError(name, { type: "server", message: issue.message });
        }
      } else if (result.review && checkedRevision === revision.current) {
        setReview({ data: result.review, token: result.token, revision: checkedRevision });
      } else if (result.id) {
        setSavedId(result.id);
        if (result.refreshed) router.replace(authorityPath + "/" + result.id);
        else setProblem({ error: "A autoridade foi salva, mas não foi possível consultar a nova revisão. Abra os detalhes antes de continuar." });
      }
    } catch {
      setProblem({ error: "Falha de comunicação. Não foi possível confirmar a gravação. Consulte o registro antes de repetir." });
    } finally {
      locked.current = false;
      setBusy(false);
    }
  }

  const sections = form.sections.map(section => <SectionRenderer key={section.id} section={section} readOnly={mode === "readOnly"} />);
  if (mode === "readOnly") return <FormProvider {...methods}><div className="space-y-5">{sections}</div></FormProvider>;

  return <FormProvider {...methods}>
    <form className="space-y-5" onSubmit={event => void methods.handleSubmit(values => submit(values))(event)}
      onChange={() => setReview(undefined)} aria-busy={busy}>
      {problem && <>
        <AgentProblem {...problem} returnTo={returnTo} />
        {!!problem.issues?.length && <ul className="list-disc pl-6">{problem.issues.map((issue, index) =>
          <li key={index}>{issue.field}: {issue.message}</li>)}</ul>}
        {problem.code === "precondition_failed" && <button type="button" className="underline" onClick={() => {
          if (window.confirm("Recarregar a versão atual e descartar as alterações não salvas?")) window.location.reload();
        }}>Recarregar versão atual</button>}
      </>}
      <fieldset disabled={busy || !!savedId || !!review} className="space-y-5">{sections}</fieldset>
      {review && <section ref={reviewRef} tabIndex={-1} aria-labelledby="agent-review" className="space-y-4 rounded-xl border border-default p-5">
        <h2 id="agent-review" className="text-lg font-semibold">Possíveis duplicidades</h2>
        <p>{blocksAgentWrite(review.data) ? "Há um conflito bloqueante. Corrija os dados para continuar." : "Revise as correspondências antes de salvar."}</p>
        <ul className="space-y-3">{review.data.items.map(item => <li key={item.id} className="rounded-lg border border-default p-3">
          <Link className="underline font-medium" href={authorityPath + "/" + item.id} target="_blank" rel="noopener noreferrer">
            {item.preferred_label} (abrir em nova aba)
          </Link>
          <p>{authorityClass(item.class_uri)} · <AgentStatusBadge status={item.status} /> · {levels[item.level]}</p>
          <ul className="list-disc pl-6">{item.reasons.map((reason, index) => <li key={index}>{reason.message}</li>)}</ul>
        </li>)}</ul>
        {review.data.has_more && <p>Há outras correspondências além das exibidas.</p>}
        <div className="flex flex-wrap items-center gap-4">
          <button type="button" className="underline" onClick={() => setReview(undefined)}>Voltar e corrigir</button>
          {!blocksAgentWrite(review.data) && <button type="button" className={buttonClass}
            onClick={() => void methods.handleSubmit(values => submit(values, true))()}>
            {mode === "create" ? "Confirmar cadastro" : "Confirmar atualização"}
          </button>}
        </div>
      </section>}
      {!review && !savedId && <button type="submit" className={buttonClass}
        disabled={busy || problem?.code === "precondition_failed"}>
        {busy ? "Verificando e salvando…" : mode === "create" ? "Cadastrar autoridade" : "Salvar alterações"}
      </button>}
      {savedId && <Link className="underline" href={authorityPath + "/" + savedId}>Consultar autoridade salva</Link>}
    </form>
  </FormProvider>;
}
