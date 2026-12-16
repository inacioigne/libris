"use client";

import { useRef, useState } from "react";
import { saveDraft } from "@/app/admin/workspaces/new/[template]/actions";
import type { Template, TemplateField } from "@/lib/templates/types";

function TextField({ field }: { field: TemplateField }) {
  const [rows, setRows] = useState([0]);
  const nextRow = useRef(1);
  const Control = field.component === "textarea" ? "textarea" : "input";

  return (
    <div className="space-y-2">
      {rows.map((row, index) => (
        <div key={row} className="flex items-end gap-3">
          <label className="flex-1 space-y-1">
            <span className="font-medium">
              {field.label}{field.multiple && ` ${index + 1}`}
              {field.required && index === 0 && " (obrigatório)"}
            </span>
            <Control
              className="block w-full rounded-lg border border-default p-2"
              name={field.id}
              minLength={field.validation?.min_length}
              maxLength={field.validation?.max_length}
            />
          </label>
          {rows.length > 1 && (
            <button type="button" className="p-2 underline"
              aria-label={`Remover ${field.label} ${index + 1}`}
              onClick={() => setRows(rows.filter(id => id !== row))}>
              Remover
            </button>
          )}
        </div>
      ))}
      {field.multiple && (
        <button type="button" className="underline"
          onClick={() => setRows([...rows, nextRow.current++])}>
          Adicionar {field.label}
        </button>
      )}
    </div>
  );
}

function supported(field: TemplateField) {
  return field.type === "string" && ["input", "textarea"].includes(field.component);
}

export function CataloguingForm({ template }: { template: Template }) {
  const sections = [...template.sections].sort((a, b) => a.order - b.order);
  const fields = sections.flatMap(section => section.fields);
  if (!fields.length) return <p>Este template não possui campos.</p>;

  return (
    <form action={saveDraft} className="space-y-4">
      <input type="hidden" name="profile_id" value={template.profile_id} />
      <input type="hidden" name="profile_version" value={template.profile_version} />

      {sections.map(section => (
        <fieldset key={section.id} className="space-y-4 rounded-xl border border-default p-5">
          <legend className="px-2 text-lg font-semibold">{section.label}</legend>
          {section.fields.map(field => supported(field)
            ? <TextField key={field.id} field={field} />
            : <p key={field.id}>{field.label}: controle não suportado ({field.component}).</p>
          )}
        </fieldset>
      ))}

      <button type="submit" disabled={!fields.every(supported)}
        className="rounded-lg border border-default px-4 py-2 font-medium disabled:opacity-50">
        Salvar rascunho
      </button>

    </form>
  );
}
