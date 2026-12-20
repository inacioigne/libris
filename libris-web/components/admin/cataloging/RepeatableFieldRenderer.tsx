"use client";
import { useFieldArray, useFormContext } from "react-hook-form";
import type { ResolvedField } from "@/lib/templates/resolve";
import { fieldRegistry } from "./registry";
export function RepeatableFieldRenderer({ field, name, readOnly }: { field: ResolvedField; name: string; readOnly?: boolean }) {
    const { control } = useFormContext(); const array = useFieldArray({ control, name }); const Component = fieldRegistry[field.component];
    if (!Component) return <p>{field.label}: controle não suportado ({field.component}).</p>;
    return (
        <fieldset className="rounded-lg border border-default p-4">
            <legend className="px-2 font-medium">
                {field.label}
            </legend>
            {
                array.fields.map(
                    (row, index) =>
                        <div key={row.id} className="relative -top-1 flex items-end gap-3">
                            <div className="flex-1">
                                <Component name={name + "." + index + ".value"} label={field.label + " " + (index + 1)} required={field.required && index === 0} readOnly={readOnly} placeholder={field.placeholder} lookup={field.lookup ?? undefined} options={field.options} /></div>{array.fields.length > 1 && !readOnly && <button type="button" className="underline" onClick={() => array.remove(index)}>Remover</button>}</div>)}{!readOnly && <button type="button" className="underline" onClick={() => array.append({ value: field.component === "number" ? null : "" })}>Adicionar {field.label}</button>}</fieldset>
    )
}
