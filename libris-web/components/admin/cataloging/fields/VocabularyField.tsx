"use client";
import { useEffect, useState } from "react";
import { useFormContext, useController } from "react-hook-form";
import type { FieldViewProps } from "../registry";
export function VocabularyField(
    { name, label, required, readOnly, lookup }:
        FieldViewProps
) {
    const { control } = useFormContext(); const { field } = useController({ name, control });
    const [query, setQuery] = useState(""); const [items, setItems] = useState<{ uri: string; label: string }[]>([]);
    const [selectedLabel, setSelectedLabel] = useState("");
    useEffect(
        () => {
            if (lookup?.kind !== "vocabulary" || !query.trim()) {
                setItems([]); return;
            }
            let active = true;
            const timer = setTimeout(
                async () => {
                    const { searchVocabulary } = await import("@/components/admin/workspaces/languages");
                    const found = await searchVocabulary(lookup.id, query).catch(() => null);
                    if (active)
                        setItems(found ?? []);
                }, 250);
            return () => {
                active = false; clearTimeout(timer);

            };
        }, [query, lookup]);

    useEffect(
        () => {
            const uri = typeof field.value === "string" ? field.value : "";
            if (!uri || selectedLabel || lookup?.kind !== "vocabulary")
                return;
            let active = true;
            import("@/components/admin/workspaces/languages").then(
                async ({ resolveVocabulary }) => {
                    const option = await resolveVocabulary(lookup.id, uri).catch(() => null);
                    if (active && option)
                        setSelectedLabel(option.label);
                });
            return () => { active = false; };
        }, [field.value, selectedLabel, lookup]);

    return (
        <div className="space-y-1">
            <label className="block">
                {label}{required && " (obrigatório)"}
            </label>
            {
                field.value &&
                <p>{selectedLabel || String(field.value)}</p>
            }
            {
                !readOnly &&
                <>
                    <input
                        value={query}
                        onChange={e => setQuery(e.target.value)}
                        placeholder="Pesquisar vocabulário"
                        className="block w-full rounded-lg border border-default p-2" />
                    <ul>{
                        items.map(x =>
                            <li key={x.uri}>
                                <button
                                    type="button"
                                    className="underline"
                                    onClick={() => {
                                        field.onChange(x.uri);
                                        setSelectedLabel(x.label);
                                        setQuery("");
                                        setItems([]);
                                    }
                                    }>
                                    {x.label}
                                </button>
                            </li>
                        )
                    }
                    </ul>
                </>
            }
        </div>
    )
}
