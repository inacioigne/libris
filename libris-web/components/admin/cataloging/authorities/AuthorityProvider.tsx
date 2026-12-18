"use client";
import { createContext, useContext, useEffect, useState, useSyncExternalStore, type ReactNode } from "react";
import { collectAuthorityReferences, isAuthorityId } from "@/lib/authorities/references";
import type { AgentReference } from "@/lib/authorities/types";
import type { ResolvedForm } from "@/lib/templates/resolve";
import { resolveAuthorityAgents } from "./actions";

type Entry = { reference: AgentReference } | { error: string } | "loading" | "missing";

function createStore() {
  const cache = new Map<string, Entry>();
  const pending = new Set<string>();
  const listeners = new Set<() => void>();
  let running = false;
  let active = false;
  function notify() { for (const listener of listeners) listener(); }
  async function flush() {
    if (running || !active) return;
    running = true;
    try {
      while (active && pending.size) {
        const ids: string[] = [];
        for (const id of pending) {
          pending.delete(id);
          ids.push(id);
          if (ids.length === 100) break;
        }
        const response = await resolveAuthorityAgents(ids).catch(() => ({ error: "Falha de comunicação." }));
        const entries = new Map<string, Entry>();
        if ("data" in response && response.data) {
          for (const reference of response.data.items) entries.set(reference.id.toLowerCase(), { reference });
          for (const id of response.data.missing_ids) entries.set(id.toLowerCase(), "missing");
        }
        for (const id of ids) if (cache.get(id) === "loading")
          cache.set(id, entries.get(id) ?? { error: response.error ?? "Resposta inválida da API." });
        notify();
      }
    } finally { running = false; }
  }
  return {
    subscribe(listener: () => void) { listeners.add(listener); return () => { listeners.delete(listener); }; },
    read(id: string) { return cache.get(id.toLowerCase()); },
    activate(value: boolean) { active = value; if (active) queueMicrotask(flush); },
    request(ids: string[], retry = false) {
      for (const raw of ids) {
        if (!isAuthorityId(raw)) continue;
        const id = raw.toLowerCase(), existing = cache.get(id);
        if (existing && !(retry && typeof existing === "object" && "error" in existing)) continue;
        pending.add(id);
        cache.set(id, "loading");
      }
      notify();
      queueMicrotask(flush);
    },
    register({ id, class_uri, status, preferred_label }: AgentReference) {
      pending.delete(id.toLowerCase());
      cache.set(id.toLowerCase(), { reference: { id, class_uri, status, preferred_label } });
      notify();
    },
  };
}
const Context = createContext<ReturnType<typeof createStore> | null>(null);
export function AuthorityProvider({ form, content, children }: { form: ResolvedForm; content?: Record<string, unknown>; children: ReactNode }) {
  const [store] = useState(createStore);
  useEffect(() => {
    store.activate(true);
    if (content) store.request(collectAuthorityReferences(form, content));
    return () => store.activate(false);
  }, [store, form, content]);
  return <Context.Provider value={store}>{children}</Context.Provider>;
}
export function useAuthority(id: string) {
  const store = useContext(Context)!;
  const entry = useSyncExternalStore(store.subscribe, () => store.read(id), () => undefined);
  useEffect(() => { if (isAuthorityId(id)) store.request([id]); }, [store, id]);
  return { entry, register: store.register, retry: () => store.request([id], true) };
}
