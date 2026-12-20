"use client";

import { useEffect, useMemo, useState } from "react";
import { useController, useFormContext } from "react-hook-form";
import { FiX } from "react-icons/fi";
import type { FieldViewProps } from "../registry";

type Term = { uri: string; label: string };

export function VocabularyField({ name, label, required, readOnly, repeatable, lookup }: FieldViewProps) {
    const { control } = useFormContext();
    const { field } = useController({ name, control });
    const [query, setQuery] = useState("");
    const [items, setItems] = useState<Term[]>([]);
    const [labels, setLabels] = useState<Record<string, string>>({});
    const values = useMemo<string[]>(() => {
        const rows = repeatable && Array.isArray(field.value) ? field.value : [field.value];
        return rows.map(row => row && typeof row === "object" ? row.value : row)
            .filter((value): value is string => typeof value === "string" && value !== "");
    }, [field.value, repeatable]);

    useEffect(() => {
        if (lookup?.kind !== "vocabulary" || !query.trim()) return;
        let active = true;
        const timer = setTimeout(async () => {
            const { searchVocabulary } = await import("@/components/admin/workspaces/languages");
            const found = await searchVocabulary(lookup.id, query).catch(() => null);
            if (active) setItems(found ?? []);
        }, 250);
        return () => { active = false; clearTimeout(timer); };
    }, [query, lookup]);

    useEffect(() => {
        if (lookup?.kind !== "vocabulary" || values.length === 0) return;
        let active = true;
        import("@/components/admin/workspaces/languages").then(async ({ resolveVocabulary }) => {
            const resolved = await Promise.all(values.map(uri => resolveVocabulary(lookup.id, uri).catch(() => null)));
            if (active) setLabels(previous => ({
                ...previous,
                ...Object.fromEntries(resolved.filter((term): term is Term => term !== null).map(term => [term.uri, term.label])),
            }));
        });
        return () => { active = false; };
    }, [values, lookup]);

    function select(term: Term) {
        const next = values.includes(term.uri) ? values : [...values, term.uri];
        field.onChange(repeatable ? next.map(value => ({ value })) : term.uri);
        setLabels(previous => ({ ...previous, [term.uri]: term.label }));
        setQuery("");
        setItems([]);
    }

    function remove(index: number) {
        field.onChange(repeatable ? values.filter((_, i) => i !== index).map(value => ({ value })) : "");
    }

    return (
        <fieldset className={repeatable ? "space-y-2 rounded-lg border border-default p-4" : "space-y-2"}>
            <legend className="px-2 font-medium">{label}{required && " (obrigatório)"}</legend>
            {values.length > 0 && <ul className="flex flex-wrap gap-2" aria-label={`Termos selecionados: ${label}`}>
                {
                values.map((uri, index) => 
                <li 
                key={`${uri}:${index}`} 
                className="inline-flex items-center gap-2 rounded border border-blue-200 bg-blue-100 px-3.5 py-1 text-sm font-medium text-blue-800 dark:bg-blue-900/40 dark:text-blue-300">
                    <span>{labels[uri] || uri}</span>
                    {
                    !readOnly && 
                    <button 
                    type="button" 
                    aria-label={`Remover ${labels[uri] || uri}`} 
                    className="cursor-pointer rounded p-1 hover:bg-blue-200 focus-visible:outline-2" 
                    onClick={() => remove(index)}>
                        <FiX aria-hidden="true" />
                    </button>}
                </li>)}
            </ul>}
            {!readOnly && <>
                <input
                    ref={element => field.ref(element)}
                    name={field.name}
                    aria-label={`Pesquisar ${label}`}
                    value={query}
                    onBlur={field.onBlur}
                    onChange={event => { setQuery(event.target.value); setItems([]); }}
                    placeholder="Pesquisar vocabulário"
                    className="block w-full rounded-lg border border-default p-2" />
                <ul>{items.filter(item => !repeatable || !values.includes(item.uri)).map(item => <li key={item.uri}>
                    <button type="button" className="underline" onClick={() => select(item)}>{item.label}</button>
                </li>)}</ul>
            </>}
        </fieldset>
    );
}
