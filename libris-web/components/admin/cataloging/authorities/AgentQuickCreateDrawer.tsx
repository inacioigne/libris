"use client";

import { useEffect, useId, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { FormProvider, useForm, useWatch } from "react-hook-form";
import { authorityClass } from "@/lib/authorities/references";
import { isQuickAgentType, quickAgentRequest, quickAgentTypes, type QuickAgentType } from "@/lib/authorities/quick-create";
import type { AgentMatchResult, AgentReference } from "@/lib/authorities/types";
import { defaults } from "@/lib/forms/serialization";
import { parseJsonPointer } from "@/lib/json-pointer";
import type { ResolvedForm } from "@/lib/templates/resolve";
import { SectionRenderer } from "../SectionRenderer";
import { AuthorityProvider } from "./AuthorityProvider";
import { createQuickAgent, loadQuickAgentForm, matchQuickAgent } from "./quick-create-actions";

const levels = { conflict: "Conflito", high: "Alta", possible: "Possível" };

export function AgentQuickCreateDrawer({ query, select, cancel }: {
  query: string;
  select(agent: AgentReference): void;
  cancel(): void;
}) {
  const id = useId();
  const dialog = useRef<HTMLDialogElement>(null);
  const typeSelect = useRef<HTMLSelectElement>(null);
  const initialLabel = useRef(query.trim());
  const submitting = useRef(false);
  const [busy, setBusy] = useState(false);
  const [type, setType] = useState<QuickAgentType>("person");
  const [attempt, setAttempt] = useState(0);
  const [form, setForm] = useState<ResolvedForm>();
  const [loadError, setLoadError] = useState("");
  const [error, setError] = useState("");
  const [review, setReview] = useState<{ key: string; matches: AgentMatchResult }>();
  const methods = useForm({ defaultValues: { preferred_label: query.trim() } as Record<string, unknown> });
  const { reset, subscribe, clearErrors, setError: setFieldError, getValues } = methods;
  const { isDirty, dirtyFields } = methods.formState;
  const values = { ...useWatch({ control: methods.control }), ...getValues() };
  const key = form ? JSON.stringify(quickAgentRequest(form, values)) : "";
  const matches = review?.key === key ? review.matches : undefined;
  const blocked = matches?.has_conflicts || matches?.items.some(candidate => candidate.blocking);

  useEffect(() => {
    const element = dialog.current!;
    element.showModal();
    typeSelect.current?.focus();
    return () => element.close();
  }, []);

  useEffect(() => {
    let current = true;
    void loadQuickAgentForm(type).then(result => {
      if (!current) return;
      if (!("data" in result) || !result.data) {
        setLoadError(result.error ?? "Formulário rápido indisponível.");
        return;
      }
      reset(defaults(result.data, { preferred_label: initialLabel.current }));
      setForm(result.data);
    }).catch(() => {
      if (current) setLoadError("Falha de comunicação ao carregar o formulário rápido.");
    });
    return () => { current = false; };
  }, [type, attempt, reset]);

  useEffect(() => subscribe({ formState: { values: true }, callback: () => setReview(undefined) }), [subscribe]);

  function changeType(next: string) {
    if (submitting.current || !isQuickAgentType(next) || next === type) return;
    const incompatible = Object.keys(dirtyFields).some(field => field !== "preferred_label");
    if (incompatible && !window.confirm("Descartar os outros campos ao trocar o tipo de agente?")) return;
    initialLabel.current = String(getValues("preferred_label") ?? "");
    setForm(undefined);
    setLoadError("");
    setError("");
    setReview(undefined);
    setType(next);
  }

  function close() {
    if (submitting.current) return;
    if ((isDirty || initialLabel.current !== query.trim())
      && !window.confirm("Descartar as alterações no cadastro do agente?")) return;
    cancel();
  }

  async function submit(document: Record<string, unknown>) {
    // console.log("[DEBUG..]", document);
    if (!form || submitting.current || blocked) return;
    submitting.current = true;
    setBusy(true);
    setError("");
    clearErrors();
    let creating = false;
    function showFailure(result: { error: string; code: string; issues: { field: string; message: string }[] }) {
      const uncertain = creating && !["conflict", "validation_error", "unauthenticated", "forbidden"].includes(result.code);
      const details = result.issues.map(issue => issue.message).join(" ");
      setError([result.error, details, uncertain ? "Consulte as correspondências antes de tentar cadastrar novamente." : ""].filter(Boolean).join(" "));
      for (const issue of result.issues) {
        if (!issue.field.startsWith("/data/")) continue;
        try {
          const path = parseJsonPointer(issue.field.slice(5)).join(".");
          setFieldError(path, { type: "server", message: issue.message });
        } catch { /* The general message still shows this issue. */ }
      }
    }
    try {
      const payload = quickAgentRequest(form, document);
      const submittedKey = JSON.stringify(payload);
      if (review?.key !== submittedKey) {
        const found = await matchQuickAgent(payload);
        if (!("data" in found)) { showFailure(found); return; }
        if (found.data.has_conflicts || found.data.has_matches || found.data.items.length) {
          setReview({ key: submittedKey, matches: found.data });
          return;
        }
      }
      creating = true;
      setReview(undefined);
      const result = await createQuickAgent(payload);
      if (!("data" in result)) { showFailure(result); return; }
      select(result.data);
    } catch {
      setError(creating
        ? "Não foi possível confirmar o cadastro. Consulte as correspondências antes de tentar novamente."
        : "Falha de comunicação ao consultar correspondências. Tente novamente.");
    } finally {
      submitting.current = false;
      setBusy(false);
    }
  }

  return createPortal(
    <dialog ref={dialog} aria-modal="true" aria-labelledby={id + "-title"} aria-describedby={id + "-description"}
      onCancel={event => { event.preventDefault(); close(); }}
      className="fixed inset-y-0 right-0 left-auto m-0 h-dvh max-h-none w-full max-w-xl overflow-y-auto overscroll-contain border-l border-default bg-white p-6 text-black backdrop:bg-black/50 dark:bg-zinc-900 dark:text-white">
      <h2 id={id + "-title"} className="text-xl font-semibold">Cadastrar novo agente</h2>
      <p id={id + "-description"}>Cadastre uma autoridade para vinculá-la ao campo de origem.</p>
      <form
        className="mt-4 space-y-4"
        aria-busy={busy}
        onSubmit={event => {
          event.stopPropagation();
          void methods.handleSubmit(submit)(event);
        }}>
        <fieldset disabled={busy} className="space-y-4">
          <label className="block">Tipo de agente
            <select ref={typeSelect} value={type} onChange={event => changeType(event.target.value)}
              className="block w-full rounded-lg border border-default bg-transparent p-2">
              {Object.entries(quickAgentTypes).map(([value, config]) => <option key={value} value={value}>{config.label}</option>)}
            </select>
          </label>
          {loadError ? <div>
            <p role="alert">{loadError}</p>
            <button type="button" className="underline" onClick={() => { setLoadError(""); setAttempt(n => n + 1); }}>Tentar novamente</button>
          </div> : !form ? <p role="status">Carregando formulário…</p> :
            <FormProvider {...methods}><AuthorityProvider form={form}>
              {form.sections.map(section => <SectionRenderer key={section.id} section={section} />)}
            </AuthorityProvider></FormProvider>}
          {error && <p role="alert">{error}</p>}
          {matches && <section aria-labelledby={id + "-matches"} className="space-y-2 rounded-lg border border-default p-3">
            <h3 id={id + "-matches"} className="font-semibold">Possíveis duplicidades</h3>
            <p role="status">{blocked ? "Conflito bloqueante: não é possível cadastrar este agente." :
              "Revise os candidatos antes de confirmar o cadastro."}</p>
            <ul className="space-y-2">
              {matches.items.map(candidate => <li key={candidate.id}>
                <strong>{candidate.preferred_label}</strong> · {authorityClass(candidate.class_uri)} · {levels[candidate.level]}
                {candidate.reasons.map((reason, index) => <p key={index}>{reason.message}</p>)}
                {candidate.status === "active" && <button type="button" className="underline"
                  onClick={() => select(candidate)}>Vincular {candidate.preferred_label}</button>}
              </li>)}
            </ul>
            {matches.has_more && <p>Há mais candidatos do que os exibidos.</p>}
          </section>}
          <div className="flex flex-wrap justify-end gap-3 border-t border-default pt-4">
            <button type="button" onClick={close} className="rounded-lg border border-default px-4 py-2">Cancelar</button>

            <button type="submit" disabled={!form || blocked}
              className="rounded-lg bg-blue-700 px-4 py-2 font-medium text-white disabled:opacity-50">
              {matches && !blocked ? "Confirmar cadastro e vincular" : "Cadastrar e vincular"}
            </button>
          </div>
        </fieldset>
        {busy && <p role="status">Verificando ou cadastrando agente…</p>}
      </form>
    </dialog>, document.body,
  );
}
