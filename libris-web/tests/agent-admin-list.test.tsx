import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { test } from "node:test";
import { renderToStaticMarkup } from "react-dom/server";
import type { ApiResult } from "../lib/api/types";
import type { AgentSearchParams, AgentSearchResult } from "../lib/authorities/types";

const load = createRequire(__filename);
function stub(path: string, exports: unknown) {
  const id = load.resolve(path);
  load.cache[id] = { filename: id, loaded: true, exports } as NodeModule;
}

test("listagem consulta a API com filtros da URL e mostra resultados, paginação e falhas", async () => {
  const calls: AgentSearchParams[] = [];
  const classUri = "http://id.loc.gov/ontologies/bibframe/Person";
  let result: ApiResult<AgentSearchResult> = { status: "ok", statusCode: 200, etag: null, location: null,
    data: { total: 6, limit: 2, offset: 2, items: [{
      id: "550e8400-e29b-41d4-a716-446655440000", type: "agent", preferred_label: "Silva, Maria",
      status: "active", class_uri: classUri, current_revision: 3, profile_id: "agent-person",
      profile_version: "1.0.0", matched_label: "Maria Silva", match_type: "alternative_label", matched_identifier: null,
    }] } };
  stub("../lib/authorities/service", { searchAgents: async (params: AgentSearchParams) => { calls.push(params); return result; } });
  stub("next/form", { default: ({ children }: { children: React.ReactNode }) => <form>{children}</form>, __esModule: true });
  const Page: typeof import("../app/admin/authority/page").default = load("../app/admin/authority/page").default;
  const render = async (query: Record<string, string> = {}) =>
    renderToStaticMarkup(await Page({ params: Promise.resolve({}), searchParams: Promise.resolve(query) }));
  const query = { q: "Maria", class_uri: classUri, profile_id: "agent-person", status: "active",
    scheme: "viaf", identifier: "12", limit: "2", offset: "2" };
  const html = await render(query);
  assert.deepEqual(calls[0], { ...query, limit: 2, offset: 2 });
  assert.match(html, /Silva, Maria/);
  assert.match(html, /Maria Silva/);
  assert.match(html, /6 registros encontrados/);
  assert.match(html, /identifier=12.*offset=4|offset=4.*identifier=12/);
  assert.match(html, /Editar/);
  assert.match(await render({ identifier: "12" }), /Informe o esquema e o identificador/);
  assert.equal(calls.length, 1);
  result = { ...result, data: { items: [], total: 0, limit: 20, offset: 0 } };
  assert.match(await render(), /Nenhuma autoridade/);
  assert.equal(calls.at(-1)?.status, "all");
  result = { status: "unauthenticated", statusCode: 401 };
  assert.match(await render(), /Entrar novamente/);
  result = { status: "forbidden", statusCode: 403 };
  assert.match(await render(), /não tem permissão/);
  result = { status: "error", statusCode: null, reason: "network" };
  assert.match(await render(), /Falha de comunicação/);
});
