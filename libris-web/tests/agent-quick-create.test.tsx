import assert from "node:assert/strict";
import { test } from "node:test";
import { createRequire } from "node:module";
import { JSDOM } from "jsdom";
import { act } from "react";
import { resolveTemplate } from "../lib/templates/resolve";
import type { AgentCreateRequest, AgentMatchItem } from "../lib/authorities/types";

const load = createRequire(__filename);
function stub(path: string, exports: unknown) {
  const filename = load.resolve(path);
  load.cache[filename] = { filename, loaded: true, exports } as NodeModule;
}

test("cadastro rápido integrado: templates reais, duplicidades, erros e vínculo no grupo de origem", async () => {
  const dom = new JSDOM("<div id='root'></div>", { pretendToBeVisual: true });
  const { window } = dom;
  Object.assign(globalThis, { window, document: window.document, HTMLElement: window.HTMLElement,
    IS_REACT_ACT_ENVIRONMENT: true, requestAnimationFrame: window.requestAnimationFrame.bind(window) });
  // JSDOM does not provide native modal focus management.
  window.HTMLDialogElement.prototype.showModal = function () { this.open = true; };
  window.HTMLDialogElement.prototype.close = function () { this.open = false; };
  let discard = false;
  window.confirm = () => discard;
  const agent = { id: "550e8400-e29b-41d4-a716-446655440000", class_uri: "http://id.loc.gov/ontologies/bibframe/Organization",
    preferred_label: "Nova organização", status: "active", type: "agent", current_revision: 1 };
  const candidate: AgentMatchItem = { ...agent, preferred_label: "Organização existente",
    level: "high", blocking: false, reasons: [{ code: "name", message: "Mesmo nome" }] };
  const requests: AgentCreateRequest[] = [];
  let match: "none" | "high" | "blocked" | "network" = "blocked";
  let create: "ok" | "conflict" | "unauthenticated" | "validation_error" = "conflict";
  const loaded: string[] = [];
  let completeCreate: (() => void) | undefined;
  let holdPerson = false;
  let releasePerson: (() => void) | undefined;
  let resolutions = 0;
  let saved = "";
  const base = "../../libris-api/cataloging_profiles/";
  const workTemplate = load(base + "work/templates/work-monograph/1.0.0.json");
  const workForm = resolveTemplate(workTemplate, load(base + "work/profiles/bibframe-work-default/2.0.0.json"));
  stub("../components/admin/cataloging/authorities/quick-create-actions", {
    loadQuickAgentForm: async (type: string) => {
      const template = load(base + "agent/templates/" + type + "-quick/1.0.0.json");
      loaded.push(template.id);
      if (type === "person" && holdPerson) await new Promise<void>(resolve => { releasePerson = resolve; });
      return { data: resolveTemplate(template, load(base + "agent/profiles/" + template.profile.id + "/1.0.0.json")) };
    },
    matchQuickAgent: async () => {
      if (match === "network") return { error: "Falha de comunicação.", code: "network", issues: [] };
      return { data: { has_conflicts: match === "blocked", has_matches: match !== "none", has_more: false,
        items: match === "none" ? [] : [{ ...candidate, blocking: match === "blocked" }] } };
    },
    createQuickAgent: async (payload: AgentCreateRequest) => {
      requests.push(payload);
      if (create === "validation_error") return { error: "Dados inválidos.", code: create,
        issues: [{ field: "/data/labels/0/label", message: "Nome inválido." }] };
      if (create !== "ok") return { error: create === "conflict" ? "Identificador em uso." : "Sessão expirada.", code: create, issues: [] };
      await new Promise<void>(resolve => { completeCreate = resolve; });
      return { data: agent };
    },
  });
  stub("../components/admin/cataloging/authorities/actions", {
    resolveAuthorityAgents: async (ids: string[]) => { resolutions++; return { data: { items: [], missing_ids: ids } }; },
    searchAuthorityAgents: async () => ({ data: { items: [], total: 0, limit: 15 } }),
  });
  stub("../app/admin/workspaces/new/[template]/actions", {
    updateDraft: async (data: FormData) => { saved = String(data.get("content_json")); },
  });
  stub("next/navigation", { useRouter: () => ({}) });
  stub("../components/admin/workspaces/languages", { resolveVocabulary: async () => null });
  const { createRoot } = load("react-dom/client") as typeof import("react-dom/client");
  const { CatalogingForm } = load("../components/admin/cataloging/CatalogingForm") as typeof import("../components/admin/cataloging/CatalogingForm");
  const root = createRoot(document.querySelector("#root")!);
  const roles = ["http://id.loc.gov/vocabulary/relators/aut"];
  const content = { title: { main_title: "Título inicial" }, contributions: [{ agent: "Anterior", roles }, { agent: "Outro", roles }] };
  const render = (readOnly: boolean) => act(async () => root.render(<CatalogingForm workspaceId="work" revision={1}
    template={workTemplate} form={workForm} content={content} readOnly={readOnly} />));
  const button = (label: string, scope: ParentNode = document) =>
    [...scope.querySelectorAll("button")].find(element => element.textContent === label)!;
  const click = (label: string) => act(async () => button(label).click());
  const dialog = () => document.querySelector("dialog")!;
  const input = (name: string) => document.querySelector<HTMLInputElement>(`input[name="${name}"]`)!;
  async function type(element: HTMLInputElement, value: string) {
    await act(async () => {
      Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, "value")!.set!.call(element, value);
      element.dispatchEvent(new window.Event("input", { bubbles: true }));
    });
  }
  async function open() {
    await click("Substituir");
    const origin = document.querySelector<HTMLInputElement>('[role="combobox"]')!;
    await type(origin, " INPA ");
    await click("+ Cadastrar novo agente");
    return origin;
  }
  try {
    await render(true);
    assert.equal(button("+ Cadastrar novo agente"), undefined);
    await render(false);
    await type(input("title.main_title"), "Título não salvo");
    const origin = await open();
    assert.equal(input("preferred_label").value, "INPA");
    assert.ok(input("content.birth_date"));
    assert.equal(document.activeElement, dialog().querySelector("select"));
    assert.equal(dialog().querySelector("form")!.parentElement!.closest("form"), null);
    await act(async () => dialog().dispatchEvent(new window.Event("cancel", { cancelable: true })));
    assert.equal(dialog(), null);
    await act(async () => { await new Promise(resolve => window.requestAnimationFrame(resolve)); });
    assert.equal(document.activeElement, origin);
    assert.match(document.body.textContent!, /Anterior/);
    assert.equal(input("title.main_title").value, "Título não salvo");

    await click("+ Cadastrar novo agente");
    await type(input("content.birth_date"), "1839");
    const select = dialog().querySelector("select")!;
    const organization = () => act(async () => {
      select.value = "organization";
      select.dispatchEvent(new window.Event("change", { bubbles: true }));
    });
    await organization();
    assert.ok(input("content.birth_date"));
    discard = true;
    await organization();
    assert.equal(input("preferred_label").value, "INPA");
    assert.equal(input("content.birth_date"), null);
    await click("Adicionar Forma variante");
    await type(input("labels.0.label"), "Sigla");
    const labelType = dialog().querySelector<HTMLSelectElement>('[name="labels.0.label_type"]')!;
    await act(async () => {
      labelType.value = "abbreviated";
      labelType.dispatchEvent(new window.Event("change", { bubbles: true }));
    });
    await click("Cadastrar e vincular");
    assert.match(dialog().textContent!, /Conflito bloqueante/);
    assert.equal(button("Cadastrar e vincular", dialog()).disabled, true);
    assert.equal(requests.length, 0);
    await click("Vincular Organização existente");
    assert.equal(dialog(), null);
    assert.match(document.body.textContent!, /Organização existente/);

    await open();
    await organizationAfterReopen();
    async function organizationAfterReopen() {
      const control = dialog().querySelector("select")!;
      await act(async () => {
        control.value = "organization";
        control.dispatchEvent(new window.Event("change", { bubbles: true }));
      });
    }
    match = "network";
    await click("Cadastrar e vincular");
    assert.match(dialog().textContent!, /Falha de comunicação/);
    match = "high";
    await click("Cadastrar e vincular");
    assert.match(dialog().textContent!, /Mesmo nome/);
    await type(input("preferred_label"), "Nova organização");
    assert.equal(button("Confirmar cadastro e vincular"), undefined);
    await click("Cadastrar e vincular");
    await click("Confirmar cadastro e vincular");
    assert.match(dialog().textContent!, /Identificador em uso/);

    match = "none";
    create = "unauthenticated";
    await click("Cadastrar e vincular");
    assert.match(dialog().textContent!, /Sessão expirada/);
    await click("Adicionar Forma variante");
    await type(input("labels.0.label"), "Sigla");
    const scheme = dialog().querySelector<HTMLSelectElement>('[name="labels.0.label_type"]')!;
    await act(async () => {
      scheme.value = "abbreviated";
      scheme.dispatchEvent(new window.Event("change", { bubbles: true }));
    });
    create = "validation_error";
    await click("Cadastrar e vincular");
    assert.equal(input("labels.0.label").getAttribute("aria-invalid"), "true");

    create = "ok";
    await click("Cadastrar e vincular");
    await click("Cadastrar e vincular");
    assert.equal(requests.length, 4);
    assert.deepEqual(requests.at(-1)?.data.labels, [{ label: "Sigla", label_type: "abbreviated" }]);
    assert.equal(requests.at(-1)?.profile_id, "agent-organization");
    await act(async () => completeCreate!());
    assert.equal(dialog(), null);
    assert.match(document.body.textContent!, /Nova organização/);
    assert.equal(resolutions, 0);
    assert.equal(saved, "");
    await click("Atualizar rascunho");
    assert.deepEqual(JSON.parse(saved).contributions, [{ agent: agent.id, roles }, { agent: "Outro", roles }]);
    assert.equal(JSON.parse(saved).title.main_title, "Título não salvo");
    assert.deepEqual([...new Set(loaded)], ["person-quick", "organization-quick"]);

    holdPerson = true;
    await open();
    assert.match(dialog().textContent!, /Carregando formulário/);
    await organizationAfterReopen();
    assert.ok(button("Adicionar Forma variante", dialog()));
    await act(async () => releasePerson!());
    assert.ok(button("Adicionar Forma variante", dialog()));
    assert.equal(input("content.birth_date"), null);
    await click("Cancelar");
  } finally {
    await act(async () => root.unmount());
    dom.window.close();
  }
});
