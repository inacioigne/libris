"use client";

import { useRef, useState } from "react";
import { saveDraft, updateDraft } from "@/app/admin/workspaces/new/[template]/actions";
import type { Template, TemplateField } from "@/lib/templates/types";

function TextField({ field, value, readOnly }: { field: TemplateField; value?: string; readOnly?: boolean }) {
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
              defaultValue={value}
              readOnly={readOnly}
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

export function CataloguingForm({ template, content, readOnly = false, workspaceId, revision }: {
  template: Template; content?: Record<string, unknown>; readOnly?: boolean; workspaceId?: string; revision?: number;
}) {
  const sections = [...template.sections].sort((a, b) => a.order - b.order);
  const fields = sections.flatMap(section => section.fields);
  if (!fields.length) return <p>Este template não possui campos.</p>;

  return (
    <form action={content ? (workspaceId ? updateDraft : undefined) : saveDraft} className="space-y-4">
      {!content && <><input type="hidden" name="profile_id" value={template.profile_id} />
        <input type="hidden" name="profile_version" value={template.profile_version} /></>}
      {workspaceId && revision !== undefined && <><input type="hidden" name="workspace_id" value={workspaceId} />
        <input type="hidden" name="revision" value={revision} /></>}

      {sections.map(section => (
        <fieldset key={section.id} className="space-y-4 rounded-xl border border-default p-5">
          <legend className="px-2 text-lg font-semibold">{section.label}</legend>
          {section.fields.map(field => supported(field)
            ? <TextField key={field.id} field={field} value={initialFieldValue(field, content)} readOnly={readOnly} />
            : <p key={field.id}>{field.label}: controle não suportado ({field.component}).</p>
          )}
        </fieldset>
      ))}

      {!content &&
        <button type="submit" disabled={!fields.every(supported)}
          className="rounded-lg border border-default px-4 py-2 font-medium disabled:opacity-50 cursor-pointer">
          Salvar rascunho
        </button>}
      {content && workspaceId && !readOnly &&
        <button type="submit" disabled={!fields.every(supported)}
          className="rounded-lg border border-default px-4 py-2 font-medium disabled:opacity-50 cursor-pointer">
          Atualizar rascunho
        </button>}

    </form>
  );
}

function initialFieldValue(field: TemplateField, content?: Record<string, unknown>): string | undefined {
  if (!content) return undefined;
  // Workspace content stores title fields under the bibliographic title object.
  const title = content.title;
  if (title && typeof title === "object" && !Array.isArray(title)) {
    const titleRecord = title as Record<string, unknown>;
    const key = field.id === "mainTitle" ? "main_title" : field.id === "subtitle" ? "subtitle" : field.id;
    const value = titleRecord[key];
    if (typeof value === "string") return value;
  }
  const value = content[field.id];
  return typeof value === "string" ? value : undefined;
}
