"use client";
import { useFieldArray, useFormContext } from "react-hook-form";
import type { ResolvedField } from "@/lib/templates/resolve";
import { parseJsonPointer } from "@/lib/json-pointer";
import { FieldRenderer } from "./FieldRenderer";

function emptyRow(group: ResolvedField) {
  const row: Record<string, unknown> = {};
  for (const child of group.fields ?? []) {
    const segments = parseJsonPointer(child.path.slice(group.path.length));
    let parent = row;
    for (const segment of segments.slice(0, -1)) {
      parent[segment] ??= {};
      parent = parent[segment] as Record<string, unknown>;
    }
    parent[segments.at(-1)!] = child.repeatable || child.component === "group" ? [] : child.component === "number" ? null : "";
  }
  return row;
}

export function GroupRenderer(
  { field, name, readOnly }:
    {
      field: ResolvedField;
      name: string;
      readOnly?: boolean
    }) {

  const { control } = useFormContext();
  const array = useFieldArray({ control, name });

  return (
    <fieldset className="space-y-3 rounded-lg border border-default p-4">
      <legend className="px-2 font-medium">{field.label}</legend>
      {
        array.fields.map((row, index) =>
          <div key={row.id} className="space-y-3 rounded border border-default p-3">
            {
              field.fields?.map(child =>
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
