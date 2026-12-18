import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { test } from "node:test";
import { JSDOM } from "jsdom";
import { act } from "react";
import { resolveTemplate } from "../lib/templates/resolve";
import type { AgentUpdateRequest } from "../lib/authorities/types";

const load = createRequire(__filename);
function stub(path: string, exports: unknown) {
  const id = load.resolve(path);
  load.cache[id] = { filename: id, loaded: true, exports } as NodeModule;
}

test("formulário completo revisa correspondências, descarta confirmação antiga e bloqueia envio simultâneo", async () => {
  const dom = new JSDOM("<div id='root'></div>", { pretendToBeVisual: true });
  const { window } = dom;
  Object.assign(globalThis, { window, self: window, document: window.document, HTMLElement: window.HTMLElement, IS_REACT_ACT_ENVIRONMENT: true });
  const id = "550e8400-e29b-41d4-a716-446655440000";
  const requests: { payload: AgentUpdateRequest; confirmation?: string }[] = [];
  let finish: (() => void) | undefined;
  let blocked = true;
  let destination = "";
  stub("../app/admin/authority/actions", {
    saveAdminAgent: async (payload: AgentUpdateRequest, _target: unknown, confirmation?: string) => {
      requests.push({ payload, confirmation });
      if (confirmation) {
        await new Promise<void>(resolve => { finish = resolve; });
        return { id, refreshed: true };
      }
      return { token: payload.data.preferred_label, review: {
        has_conflicts: blocked, has_matches: true, has_more: true,
        items: [{ id, preferred_label: "Maria existente", class_uri: "http://id.loc.gov/ontologies/bibframe/Person",
          status: "active", level: blocked ? "conflict" : "possible", blocking: blocked,
          reasons: [{ code: "label", message: "Nome semelhante" }] }],
      } };
    },
  });
  stub("next/navigation", { useRouter: () => ({ replace: (href: string) => { destination = href; } }) });
  stub("../components/admin/cataloging/authorities/actions", {});
  stub("../components/admin/cataloging/authorities/quick-create-actions", {});
  stub("../components/admin/workspaces/languages", {});
  const { createRoot } = load("react-dom/client") as typeof import("react-dom/client");
  const { AgentForm } = load("../components/admin/authorities/AgentForm") as typeof import("../components/admin/authorities/AgentForm");
  const base = "../../libris-api/cataloging_profiles/agent/";
  const form = resolveTemplate(load(base + "templates/person-default/1.0.0.json"), load(base + "profiles/agent-person/1.0.0.json"));
  const root = createRoot(document.querySelector("#root")!);
  const button = (label: string) => [...document.querySelectorAll("button")].find(node => node.textContent === label);
  const click = (label: string) => act(async () => button(label)!.click());
  const type = (name: string, value: string) => act(async () => {
    const field = document.querySelector<HTMLInputElement>(`input[name="${name}"]`)!;
    Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, "value")!.set!.call(field, value);
    field.dispatchEvent(new window.Event("input", { bubbles: true }));
  });
  try {
    await act(async () => root.render(<AgentForm form={form} mode="create" returnTo="/admin/authority/new/person" />));
    assert.ok(document.querySelector('input[name="content.birth_date"]'));
    await type("preferred_label", "Maria");
    await click("Adicionar Forma variante");
    assert.ok(document.querySelector('input[name="labels.0.label"]'));
    await click("Remover Forma variante");
    await click("Adicionar Identificador");
    assert.ok(document.querySelector('input[name="identifiers.0.value"]'));
    await click("Remover Identificador");
    await click("Cadastrar autoridade");
    assert.match(document.body.textContent!, /conflito bloqueante/);
    assert.equal(button("Confirmar cadastro"), undefined);

    await click("Voltar e corrigir");
    blocked = false;
    await click("Cadastrar autoridade");
    assert.ok(button("Confirmar cadastro"));
    await click("Voltar e corrigir");
    await type("preferred_label", "Maria Silva");
    assert.equal(button("Confirmar cadastro"), undefined);
    await click("Cadastrar autoridade");
    assert.equal(requests.at(-1)?.confirmation, undefined);
    assert.equal(requests.at(-1)?.payload.data.preferred_label, "Maria Silva");

    await act(async () => {
      const confirm = button("Confirmar cadastro")!;
      confirm.click();
      confirm.click();
    });
    assert.equal(requests.filter(request => request.confirmation).length, 1);
    assert.equal(requests.at(-1)?.confirmation, "Maria Silva");
    await act(async () => finish!());
    assert.equal(destination, "/admin/authority/" + id);
  } finally {
    await act(async () => root.unmount());
    window.close();
  }
});
