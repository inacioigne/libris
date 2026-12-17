"use client";
import { useFieldArray, useFormContext } from "react-hook-form";
import type { ResolvedField } from "@/lib/templates/resolve";
import { FieldRenderer } from "./FieldRenderer";
export function GroupRenderer({ field, name, readOnly }: { field: ResolvedField; name: string; readOnly?: boolean }) {
 const { control } = useFormContext(); const array = useFieldArray({ control, name });
 return <fieldset className="space-y-3 rounded-lg border border-default p-4"><legend className="px-2 font-medium">{field.label}</legend>{array.fields.map((row, index) => <div key={row.id} className="space-y-3 rounded border border-default p-3">{field.fields?.map(child => <FieldRenderer key={child.path} field={child} name={name + "." + index + "." + child.path.split("/").at(-1)} readOnly={readOnly} />)}{!readOnly && <button type="button" className="underline" onClick={()=>array.remove(index)}>Remover {field.label}</button>}</div>)}{!readOnly && <button type="button" className="underline" onClick={()=>array.append({})}>Adicionar {field.label}</button>}</fieldset>;
}
