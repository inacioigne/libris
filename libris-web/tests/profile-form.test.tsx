import assert from "node:assert/strict";
import { test } from "node:test";
import { renderToStaticMarkup } from "react-dom/server";
import { ProfileForm } from "../components/admin/workspaces/ProfileForm";
import { formSections } from "../lib/cataloging-profiles/form";
import profile from "../../api/cataloging_profiles/bibframe-work-default/1.0.0.json";

function render(initial: Record<string, unknown>, readOnly = false) {
  const sections = profile.sections;
  assert.ok(formSections(sections));
  return renderToStaticMarkup(<ProfileForm {...{ sections, initial, readOnly }} />);
}

test("abre rascunho vazio e mantém a ordem das quatro seções", () => {
  const html = render({});
  let last = -1;
  for (const section of profile.sections) {
    const position = html.indexOf(section.label);
    assert.ok(position > last);
    last = position;
  }
  assert.match(html, /Adicionar: Resumos/);
});

test("reabre valores aninhados, grupos repetidos e referência sem fonte", () => {
  const html = render({title: {main_title: "Preferido"}, variant_titles: [{main_title: "Primeiro"}, {main_title: "Segundo"}],
    summaries: [{text: "Resumo recuperado"}], subjects: ["urn:assunto:1"]}, true);
  for (const saved of ["Preferido", "Primeiro", "Segundo", "Resumo recuperado", "urn:assunto:1"]) assert.ok(html.includes(saved));
  assert.doesNotMatch(html, /<button/);
});

test("rejeita cardinalidade inválida em campo aninhado", () => {
  const sections: import("../lib/cataloging-profiles/form").Section[] = structuredClone(profile.sections);
  sections[0].fields[0].fields![0].max_occurs = 0;
  assert.equal(formSections(sections), false);
});
