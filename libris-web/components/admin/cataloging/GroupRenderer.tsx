"use client";
import { useFieldArray, useFormContext } from "react-hook-form";
import type { ResolvedField } from "@/lib/templates/resolve";
import { parseJsonPointer } from "@/lib/json-pointer";
import { emptyRow } from "@/lib/forms/emptyRow";
import { FieldRenderer } from "./FieldRenderer";

export function GroupRenderer(
  { field, name, readOnly }:
    {
      field: ResolvedField;
      name: string;
      readOnly?: boolean
    }) {

  const { control } = useFormContext();
  const array = useFieldArray({ control, name });

  // console.log("[DEBUG..]", field.fields);

  return (
    <fieldset className="space-y-3 rounded-lg border border-default p-4">
      <legend className="px-2 font-medium">{field.label}</legend>
      {
        array.fields.map((row, index) =>
          <div key={row.id} className="space-y-3 rounded border border-default p-3">
            {
              field.fields?.map(child =>
                // <>
                // <pre>{JSON.stringify(child, null, 2)}</pre>
                <FieldRenderer
                  key={child.path}
                  field={child}
                  name={name + "." + index + "." + parseJsonPointer(child.path.slice(field.path.length)).join(".")}
                  readOnly={readOnly} />                 
              )
            }
            {
              !readOnly && <button
                type="button"
                className="underline"
                onClick={() => array.remove(index)}>
                Remover {field.label}
              </button>
            }
          </div>
        )
      }

      {
        !readOnly && <button
          type="button"
          className="underline"
          onClick={() => array.append(emptyRow(field))}>
          Adicionar {field.label}
        </button>
      }
    </fieldset>
  )
}
