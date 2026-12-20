"use client";
import type { ResolvedField } from "@/lib/templates/resolve";
import { fieldRegistry } from "./registry";
import { GroupRenderer } from "./GroupRenderer";
import { RepeatableFieldRenderer } from "./RepeatableFieldRenderer";
export function FieldRenderer(
    { field, name, readOnly }: 
    { field: ResolvedField; name: string; readOnly?: boolean }) {

    if (field.component === "group") 
        return <GroupRenderer field={field} name={name} readOnly={readOnly} />;
    if (field.repeatable && field.component !== "vocabulary-autocomplete") 
        return <RepeatableFieldRenderer field={field} name={name} readOnly={readOnly} />;
    
    const Component = fieldRegistry[field.component];
    
    if (!Component) return <p>{field.label}: controle não suportado ({field.component}).</p>;

    return <Component
        name={name}
        label={field.label}
        required={field.required}
        repeatable={field.repeatable}
        readOnly={readOnly}
        placeholder={field.placeholder}
        lookup={field.lookup ?? undefined}
        options={field.options} />;
}
