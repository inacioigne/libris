"use client";
import { useEffect, useRef, useState, type Ref } from "react";
import type { AgentSearchItem, AgentReference } from "@/lib/authorities/types";
import { authorityClass } from "@/lib/authorities/references";
import { searchAuthorityAgents } from "./actions";

type Props = { id: string; placeholder?: string; error?: string; inputRef: Ref<HTMLInputElement>;
  onBlur(): void; select(agent: AgentReference): void; cancel?(): void; quickCreate?(query: string): void };
export function AuthorityCombobox({ id, placeholder, error, inputRef, onBlur, select, cancel, quickCreate }: Props) {
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [index, highlight] = useState(-1);
  const [items, setItems] = useState<AgentSearchItem[]>([]);
  const [message, setMessage] = useState("");
  const [failed, setFailed] = useState(false);
  const generation = useRef(0);
  function clear() {
    generation.current++;
    setItems([]); highlight(-1); setMessage(""); setFailed(false);
  }
  const q = query.trim();
  useEffect(() => {
    if (!open || q.length < 2) return;
    let active = true;
    const token = generation.current;
    const timer = setTimeout(async () => {
      setMessage("Pesquisando agentes…");
      const result = await searchAuthorityAgents(q).catch(() => ({ error: "Falha de comunicação." }));
      if (!active || token !== generation.current) return;
      if (!("data" in result) || !result.data) {
        setFailed(true); setMessage(result.error); return;
      }
      const options = result.data.items.filter(agent => agent.status === "active");
      setItems(options);
      setMessage(!options.length ? "Nenhum agente encontrado." : result.data.total > result.data.limit
        ? "Refine a pesquisa para encontrar outros resultados." : "");
    }, 300);
    return () => { active = false; clearTimeout(timer); };
  }, [open, q, attempt]);
  const expanded = open && items.length > 0;
  return <div className="space-y-1">
    <input id={id} ref={inputRef} role="combobox" aria-autocomplete="list" aria-expanded={expanded}
      aria-controls={id + "-list"} aria-activedescendant={expanded && index >= 0 ? id + "-" + index : undefined}
      aria-invalid={!!error} aria-describedby={[id + "-status", error && id + "-error"].filter(Boolean).join(" ")}
      value={query} maxLength={300} autoComplete="off" className="block w-full rounded-lg border border-default p-2"
      placeholder={placeholder ?? "Pesquisar pessoa, instituição ou identificador"}
      onFocus={() => setOpen(true)} onBlur={() => { onBlur(); setOpen(false); generation.current++; }}
      onChange={event => { if (event.target.value.trim() !== q) clear(); setQuery(event.target.value); setOpen(true); }}
      onKeyDown={event => {
        if (event.nativeEvent.isComposing || event.keyCode === 229) return;
        if (event.key === "Enter") { event.preventDefault(); if (expanded && index >= 0) select(items[index]); }
        if (event.key === "Escape") { event.preventDefault(); clear(); setOpen(false); cancel?.(); }
        if (expanded && ["ArrowDown", "ArrowUp"].includes(event.key)) {
          event.preventDefault();
          highlight(event.key === "ArrowDown" ? (index + 1) % items.length : (index <= 0 ? items.length : index) - 1);
        }
      }} />
    <ul id={id + "-list"} role="listbox" aria-labelledby={id + "-label"} hidden={!expanded} className="rounded-lg border border-default">
      {items.map((agent, i) => <li key={agent.id} id={id + "-" + i} role="option" aria-selected={index === i}
        className="cursor-pointer p-2 aria-selected:bg-blue-100 aria-selected:text-black"
        onMouseDown={event => event.preventDefault()} onClick={() => select(agent)}>
        <strong>{agent.preferred_label}</strong> · {authorityClass(agent.class_uri)}
        {agent.matched_label && agent.matched_label !== agent.preferred_label && <div>Forma variante: {agent.matched_label}</div>}
        {agent.matched_identifier && <div>{agent.matched_identifier.scheme} {agent.matched_identifier.value}</div>}
      </li>)}
    </ul>
    <p id={id + "-status"} aria-live="polite">{q.length < 2 ? "Digite pelo menos 2 caracteres." : message}</p>
    {quickCreate && <button type="button" className="block underline" onClick={() => quickCreate(q)}>+ Cadastrar novo agente</button>}
    {failed && <button type="button" onClick={() => { clear(); setOpen(true); setAttempt(n => n + 1); }}>Tentar novamente</button>}
  </div>;
}
