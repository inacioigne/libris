"use client";
import { useId, useRef, useState } from "react";
import { useController, useFormContext } from "react-hook-form";
import { authorityClass, isAuthorityId } from "@/lib/authorities/references";
import type { AgentReference } from "@/lib/authorities/types";
import { useAuthority } from "../authorities/AuthorityProvider";
import { AuthorityCombobox } from "../authorities/AuthorityCombobox";
import { AgentQuickCreateDrawer } from "../authorities/AgentQuickCreateDrawer";
import type { FieldViewProps } from "../registry";

export function AuthorityField(props: FieldViewProps) {
  const { control } = useFormContext();
  const { field, fieldState } = useController({ control, name: props.name, defaultValue: "" });
  const value = String(field.value ?? "");
  const origin = useRef<HTMLDivElement>(null);
  function restoreFocus() {
    requestAnimationFrame(() => origin.current?.querySelector<HTMLElement>('[role="combobox"], [data-authority-replace]')?.focus());
  }
  return (
    <div ref={origin}>
      <AuthorityControl
        key={value}
        restoreFocus={restoreFocus}
        {...props}
        value={value}
        change={field.onChange}
        blur={field.onBlur}
        inputRef={field.ref}
        error={fieldState.error?.message} />
    </div>
  )
}

function AuthorityControl({ label, required, readOnly, placeholder, lookup, value, change, blur, inputRef, error, restoreFocus }:
  FieldViewProps & { value: string; change(value: string): void; blur(): void; inputRef(node: HTMLElement | null): void; error?: string; restoreFocus(): void }) {
  const id = useId();
  const supported = lookup?.kind === "authority" && lookup.id === "agent";
  const { entry, register, retry } = useAuthority(supported ? value : "");
  const [replacing, setReplacing] = useState(false);
  const [quickQuery, setQuickQuery] = useState<string | null>(null);
  const reference = typeof entry === "object" && "reference" in entry ? entry.reference : null;
  function select(agent: AgentReference) {
    register(agent); change(agent.id); blur(); setReplacing(false);
  }
  return (
    <div role="group" aria-labelledby={id + "-label"}
      aria-describedby={error ? id + "-error" : undefined} className="space-y-2">
      <label id={id + "-label"} htmlFor={id}>{label}{required && " (obrigatório)"}</label>
      {!supported ?
        <p>Autoridade ainda não suportada. {value}</p> :
        <>
          {
            value &&
            <div className="space-y-1 rounded-lg border border-default p-3">
              {reference ? <>
                <strong>{reference.preferred_label}</strong>{reference.class_uri && <> · {authorityClass(reference.class_uri)}</>}
                {reference.status === "inactive" && <p>Esta autoridade está inativa. Verifique a referência antes da publicação.</p>}</> :
                <>
                  <p aria-live="polite">{!isAuthorityId(value) ? "Referência ainda não vinculada a uma autoridade." :
                    entry === "missing" ? "Autoridade não encontrada." : typeof entry === "object" && "error" in entry ? entry.error : "Resolvendo autoridade…"}</p>
                  {!isAuthorityId(value) && <small>{value}</small>}</>
              }

              {typeof entry === "object" && "error" in entry && <button type="button" onClick={retry}>Tentar novamente</button>}
              {!readOnly && <div className="flex gap-3 underline">
                <button type="button" data-authority-replace={!replacing || undefined} ref={!replacing ? inputRef : undefined} onClick={() => setReplacing(!replacing)}>{replacing ? "Cancelar substituição" : "Substituir"}</button>
                <button type="button" onClick={() => { change(""); blur(); }}>Remover</button>
              </div>}
            </div>
          }

          {
            !readOnly && (!value || replacing) &&
            <AuthorityCombobox
              id={id} 
              placeholder={placeholder} 
              error={error}
              inputRef={inputRef}
              onBlur={blur}
              select={select}
              cancel={() => setReplacing(false)}
              quickCreate={setQuickQuery} />
          }

          {
            !readOnly && quickQuery !== null &&
            <AgentQuickCreateDrawer
              query={quickQuery}
              select={agent => { select(agent); setQuickQuery(null); restoreFocus(); }}
              cancel={() => { setQuickQuery(null); restoreFocus(); }} />
          }
        </>}
      {error && <p id={id + "-error"} role="alert">{error}</p>}
    </div>
  )
}
