"use client";
import type { ResolvedSection } from "@/lib/templates/resolve";
import { FieldRenderer } from "./FieldRenderer";

export function SectionRenderer(
    { section, readOnly }:
        { section: ResolvedSection; readOnly?: boolean }
) {
    
    return <fieldset className="space-y-4 rounded-xl border border-default p-5">
        <legend className="px-2 text-lg font-semibold">
            {section.label}
        </legend>
        
        {
            section.fields.map((field, index) => {
                const name = field.path.replace(/^\//, "").split("/").map(s => s.replace(/~1/g, "/").replace(/~0/g, "~")).join(".");
                return <FieldRenderer
                    key={field.path + ":" + index}
                    field={field}
                    name={name}
                    readOnly={readOnly} />;
            })}
    </fieldset>;
}
