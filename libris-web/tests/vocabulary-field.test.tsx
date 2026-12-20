import assert from "node:assert/strict";
import { createRequire } from "node:module";
import test from "node:test";
import { act } from "react";
import { FormProvider, useForm, type UseFormReturn } from "react-hook-form";
import { JSDOM } from "jsdom";
import { defaults, serialized } from "../lib/forms/serialization";
import type { ResolvedField, ResolvedForm } from "../lib/templates/resolve";

const load = createRequire(__filename);
const terms = [{ uri: "urn:pt", label: "Português" }, { uri: "urn:en", label: "Inglês" }];
const field: ResolvedField = { path: "/language", label: "Idioma", component: "vocabulary-autocomplete",
    value_type: "reference", required: false, repeatable: true, lookup: { kind: "vocabulary", id: "loc-languages" } };
const form: ResolvedForm = { id: "test", version: "1", profile_id: "test", profile_version: "1",
    sections: [{ id: "main", label: "Principal", order: 1, fields: [field] }] };

test("vocabulário acumula termos e remove badges preservando o documento enviado à API", async () => {
    const dom = new JSDOM("<div id='root'></div>");
    Object.assign(globalThis, { window: dom.window, document: dom.window.document,
        HTMLElement: dom.window.HTMLElement, IS_REACT_ACT_ENVIRONMENT: true });
    const filename = load.resolve("../components/admin/workspaces/languages");
    load.cache[filename] = { filename, loaded: true, exports: {
        searchVocabulary: async () => terms,
        resolveVocabulary: async (_id: string, uri: string) => terms.find(term => term.uri === uri) ?? null,
    } } as NodeModule;
    for (const path of ["../components/admin/cataloging/authorities/actions", "../components/admin/cataloging/authorities/quick-create-actions"]) {
        const filename = load.resolve(path);
        load.cache[filename] = { filename, loaded: true, exports: {} } as NodeModule;
    }
    const { createRoot } = load("react-dom/client") as typeof import("react-dom/client");
    const { FieldRenderer } = load("../components/admin/cataloging/FieldRenderer") as typeof import("../components/admin/cataloging/FieldRenderer");
    let methods: UseFormReturn;
    function Harness({ readOnly = false, repeatable = true }) {
        methods = useForm({ defaultValues: defaults(form, { language: [terms[0].uri] }) });
        return <FormProvider {...methods}><FieldRenderer field={{ ...field, repeatable }} name="language" readOnly={readOnly} /></FormProvider>;
    }
    const root = createRoot(document.querySelector("#root")!);
    const click = async (selector: string) => act(async () => (document.querySelector(selector) as HTMLElement).click());
    const search = async () => {
        await act(async () => {
            const input = document.querySelector("input")!;
            Object.getOwnPropertyDescriptor(dom.window.HTMLInputElement.prototype, "value")!.set!.call(input, "idioma");
            input.dispatchEvent(new dom.window.Event("input", { bubbles: true }));
        });
        await act(async () => { await new Promise(resolve => setTimeout(resolve, 350)); });
    };
    try {
        await act(async () => root.render(<Harness />));
        assert.ok(document.querySelector('[aria-label="Remover Português"]'));
        assert.equal(document.querySelectorAll("input").length, 1);
        assert.doesNotMatch(document.body.textContent!, /Adicionar Idioma/);
        await search();
        assert.deepEqual(Array.from(document.querySelectorAll("button.underline"), b => b.textContent), ["Inglês"]);
        await click("button.underline");
        assert.deepEqual(serialized(form, methods!.getValues()), { language: ["urn:pt", "urn:en"] });
        assert.equal(document.querySelector("input")!.value, "");
        assert.equal(document.querySelectorAll("button[aria-label^='Remover']").length, 2);
        await click('[aria-label="Remover Português"]');
        assert.deepEqual(serialized(form, methods!.getValues()), { language: ["urn:en"] });
        await click('[aria-label="Remover Inglês"]');
        assert.deepEqual(serialized(form, methods!.getValues()), { language: [] });
        await search();
        await click("button.underline");
        assert.deepEqual(serialized(form, methods!.getValues()), { language: ["urn:pt"] });
        await act(async () => methods!.reset(defaults(form, { language: ["urn:en"] })));
        assert.ok(document.querySelector('[aria-label="Remover Inglês"]'));
        assert.equal(document.querySelector('[aria-label="Remover Português"]'), null);
        await act(async () => root.render(<Harness readOnly />));
        assert.equal(document.querySelectorAll("input, button").length, 0);
        assert.match(document.body.textContent!, /Inglês/);
        await act(async () => {
            root.render(<Harness repeatable={false} />);
            methods!.reset({ language: "urn:en" });
        });
        await search();
        await click("button.underline");
        assert.equal(methods!.getValues("language"), "urn:pt");
        assert.equal(document.querySelectorAll("button[aria-label^='Remover']").length, 1);
        await click('[aria-label="Remover Português"]');
        assert.equal(methods!.getValues("language"), "");
    } finally {
        await act(async () => root.unmount());
        dom.window.close();
    }
});
