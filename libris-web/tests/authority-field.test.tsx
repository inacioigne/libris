import assert from "node:assert/strict";
import { test } from "node:test";
import { createRequire } from "node:module";
import { JSDOM } from "jsdom";
import { act } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { useFormContext } from "react-hook-form";
import { CardWorkspace } from "../components/admin/workspaces/cardWorkspace";
import { resolveTemplate } from "../lib/templates/resolve";

const load = createRequire(__filename);
function stub(path: string, exports: unknown) {
  const filename = load.resolve(path);
  load.cache[filename] = { filename, loaded: true, exports } as NodeModule;
}
const base = "../../libris-api/cataloging_profiles/work/";
const template = load(base + "templates/work-monograph/1.0.0.json");
const form = resolveTemplate(template, load(base + "profiles/bibframe-work-default/2.0.0.json"));
const ids = Array.from({ length: 250 }, (_, i) => "550e8400-e29b-41d4-a716-" + String(i).padStart(12, "0"));
const agent = { id: ids[0], preferred_label: "Machado", class_uri: "http://id.loc.gov/ontologies/bibframe/Person", status: "active" };

test("card exibe nomes na ordem das ocorrências e mantém os estados distintos", () => {
  const workspace = { id: "work", state: "open", revision: 3, title: "Dom Casmurro", updated_at: "2026-12-18T12:00:00Z" };
  assert.match(renderToStaticMarkup(<CardWorkspace workspace={{ ...workspace, authors: [] }} />), /Autores não informados/);

  const authors = [ids[0], ids[1], ids[0], ids[2], "legado", ids[3]];
  const machado = { id: ids[0], preferred_label: "Machado", status: "inactive", resolution: "resolved" } as const;
  const html = renderToStaticMarkup(<CardWorkspace workspace={{ ...workspace, authors, resolvedAuthors: [
    machado, { ...machado, id: ids[1], preferred_label: "Alencar", status: "active" }, machado,
    { id: ids[2], resolution: "missing", preferred_label: null, status: null },
    { id: "legado", resolution: "invalid", preferred_label: null, status: null },
    { id: ids[3], resolution: "error", preferred_label: null, status: null },
  ] }} />);
  assert.match(html, /Agentes vinculados:.*Machado.*inativa.*Alencar.*Machado.*Autoridade não encontrada.*Referência inválida.*Não foi possível resolver o nome/);
  assert.ok(authors.every(id => !html.includes(id)));
});

test("formulário dinâmico: lotes, reabertura, edição por teclado e documento enviado", async () => {
  const dom = new JSDOM("<div id='root'></div>");
  Object.assign(globalThis, { window: dom.window, document: dom.window.document, HTMLElement: dom.window.HTMLElement,
    IS_REACT_ACT_ENVIRONMENT: true });
  const batches: string[][] = [], searches: string[] = [];
  let resolutionFailure = false;
  let saved = "";
  let finishOld: (result: unknown) => void = () => {};
  stub("../components/admin/cataloging/authorities/actions", {
    resolveAuthorityAgents: async (ids: string[]) => {
      batches.push(ids);
      if (resolutionFailure) return { error: "Tempo limite excedido." };
      return { data: { items: [{ ...agent, status: "inactive" }], missing_ids: ids.filter(id => id !== agent.id) } };
    },
    searchAuthorityAgents: async (q: string) => {
      searches.push(q);
      if (q === "antiga") return new Promise(resolve => { finishOld = resolve; });
      if (q === "erro") return { error: "Falha de comunicação." };
      if (q === "vazio") return { data: { items: [], total: 0, limit: 15 } };
      return { data: { items: [{ ...agent, matched_label: "Assis", matched_identifier: { scheme: "local", value: "123" } }], total: 20, limit: 15 } };
    },
  });
  stub("../app/admin/workspaces/new/[template]/actions", {
    updateDraft: async (data: FormData) => { saved = String(data.get("content_json")); },
  });
  stub("../components/admin/cataloging/authorities/quick-create-actions", {});
  stub("next/navigation", { useRouter: () => ({}) });
  stub("../components/admin/workspaces/languages", { resolveVocabulary: async () => null });
  const { createRoot } = load("react-dom/client") as typeof import("react-dom/client");
  const sectionPath = "../components/admin/cataloging/SectionRenderer";
  const { SectionRenderer } = load(sectionPath) as typeof import("../components/admin/cataloging/SectionRenderer");
  stub(sectionPath, {
    SectionRenderer: function ObservedSection(props: Parameters<typeof SectionRenderer>[0]) {
      const { formState: { isDirty } } = useFormContext();
      return <><output data-dirty={isDirty} /><SectionRenderer {...props} /></>;
    },
  });
  const { CatalogingForm } = load("../components/admin/cataloging/CatalogingForm") as typeof import("../components/admin/cataloging/CatalogingForm");
  const root = createRoot(document.querySelector("#root")!);
  const roles = ["http://id.loc.gov/vocabulary/relators/aut"];
  const content = { title: { main_title: "Teste" }, contributions: [{ agent: "Legado", roles }, { agent: agent.id, roles }] };
  const render = (key: string, readOnly: boolean, initial: Record<string, unknown>) => act(async () =>
    root.render(<CatalogingForm key={key} workspaceId="work" revision={1} template={template} form={form} content={initial} readOnly={readOnly}/>));
  await render("view", true, { contributions: [...ids, ...ids.slice(0, 2)].map(agent => ({ agent })), language: [],
  });
  assert.deepEqual(batches, [ids.slice(0, 100), ids.slice(100, 200), ids.slice(200)]);
  assert.match(document.body.textContent!, /Machado · Pessoa/);
  assert.match(document.body.textContent!, /inativa/);
  assert.ok(!document.body.textContent!.includes(ids[1]));
  assert.doesNotMatch(document.body.textContent!, /Substituir|Remover|Atualizar rascunho/);
  assert.match(document.body.textContent!, /Autoridade não encontrada/);
  assert.equal(document.querySelector('[role="combobox"]'), null);
  await render("edit", false, content);
  assert.match(document.body.textContent!, /Machado · Pessoa/);
  assert.equal(document.querySelector('[data-dirty="true"]'), null);
  const click = async (label: string) => act(async () => Array.from(document.querySelectorAll("button")).find(b => b.textContent === label)!.click());
  await click("Atualizar rascunho");
  assert.deepEqual(JSON.parse(saved).contributions, content.contributions);
  saved = "";
  await click("Substituir");
  const input = document.querySelector<HTMLInputElement>('[role="combobox"]')!;
  async function type(query: string) {
    await act(async () => {
      Object.getOwnPropertyDescriptor(dom.window.HTMLInputElement.prototype, "value")!.set!.call(input, query);
      input.dispatchEvent(new dom.window.Event("input", { bubbles: true }));
    });
  }
  const debounce = () => act(async () => { await new Promise(resolve => setTimeout(resolve, 330)); });
  await type("a");
  await debounce();
  assert.deepEqual(searches, []);
  await type("antiga");
  assert.deepEqual(searches, []);
  await debounce();
  assert.match(document.body.textContent!, /Pesquisando agentes/);
  await type("erro");
  await debounce();
  assert.match(document.body.textContent!, /Falha de comunicação/);
  await type("vazio");
  await debounce();
  assert.match(document.body.textContent!, /Nenhum agente encontrado/);
  await type(" ma ");
  await debounce();
  assert.deepEqual(searches, ["antiga", "erro", "vazio", "ma"]);
  await act(async () => finishOld({ data: { items: [], total: 0, limit: 15 } }));
  assert.match(document.querySelector('[role="option"]')!.textContent!, /Machado/);
  assert.match(document.body.textContent!, /Forma variante: Assis/);
  assert.match(document.body.textContent!, /local 123/);
  assert.match(document.body.textContent!, /Refine a pesquisa/);
  for (const key of ["ArrowDown", "ArrowUp", "Enter"]) await act(async () => {
    input.dispatchEvent(new dom.window.KeyboardEvent("keydown", { key, bubbles: true, cancelable: true }));
  });
  assert.equal(saved, "");
  assert.ok(document.querySelector('[data-dirty="true"]'));
  await click("Atualizar rascunho");
  assert.deepEqual(JSON.parse(saved).contributions, [{ agent: agent.id, roles }, { agent: agent.id, roles }]);
  await click("Substituir");
  await click("Cancelar substituição");
  assert.equal(document.querySelector('[role="combobox"]'), null);
  assert.equal(batches.length, 4);
  await click("Remover Contribuição");
  await click("Atualizar rascunho");
  assert.deepEqual(JSON.parse(saved).contributions, [{ agent: agent.id, roles }]);
  await click("Remover");
  await click("Atualizar rascunho");
  assert.deepEqual(JSON.parse(saved).contributions, [{ agent: "", roles }]);
  await click("Adicionar Contribuição");
  const inputs = Array.from(document.querySelectorAll<HTMLInputElement>('[role="combobox"]'));
  assert.equal(inputs.length, 2);
  assert.notEqual(inputs[0].id, inputs[1].id);
  await act(async () => {
    for (const [index, element] of inputs.entries()) {
      Object.getOwnPropertyDescriptor(dom.window.HTMLInputElement.prototype, "value")!.set!.call(element, "busca" + index);
      element.dispatchEvent(new dom.window.Event("input", { bubbles: true }));
    }
  });
  await debounce();
  assert.deepEqual(searches.slice(-2), ["busca0", "busca1"]);
  await act(async () => (document.querySelector('[role="option"]') as HTMLElement).click());
  assert.equal(document.querySelectorAll('[role="combobox"]').length, 1);
  resolutionFailure = true;
  await render("retry", true, { contributions: [{ agent: agent.id }] });
  assert.match(document.body.textContent!, /Tempo limite excedido/);
  resolutionFailure = false;
  await click("Tentar novamente");
  assert.match(document.body.textContent!, /Machado/);
  await act(async () => root.unmount());
  dom.window.close();
});
