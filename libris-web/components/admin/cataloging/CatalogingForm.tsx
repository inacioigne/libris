"use client";
import { useForm, FormProvider } from "react-hook-form";
import type { ResolvedForm } from "@/lib/templates/resolve";
import { SectionRenderer } from "./SectionRenderer";
import { saveDraft, updateDraft } from "@/app/admin/workspaces/new/[template]/actions";
import { publishDraft, validateDraft } from "@/app/admin/workspaces/new/[template]/actions";
import { getJsonPointer, parseJsonPointer } from "@/lib/json-pointer";
import { useState } from "react";
import { useRouter } from "next/navigation";

function defaults(form: ResolvedForm, initial?: Record<string, unknown>) {
  const result = structuredClone(initial ?? {});
  function normalize(fields: ResolvedForm["sections"][number]["fields"]) {
    for (const field of fields) {
      if (field.component === "group") { const values = getJsonPointer(result, field.path); if (Array.isArray(values)) { const normalized = values.map(item => { const group = item && typeof item === "object" ? item as Record<string, unknown> : {}; const copy = { ...group }; for (const child of field.fields ?? []) if (child.repeatable && Array.isArray(copy[child.path.split("/").at(-1)!])) copy[child.path.split("/").at(-1)!] = (copy[child.path.split("/").at(-1)!] as unknown[]).map(value => ({ value })); return copy; }); assign(result, field.path, normalized); } normalize(field.fields ?? []); continue; }
      if (field.repeatable) { const values = getJsonPointer(result, field.path); if (Array.isArray(values)) assign(result, field.path, values.map(value => value && typeof value === "object" && "value" in value ? value : ({ value }))); }
      if (getJsonPointer(result, field.path) !== undefined) continue;
      const segments = parseJsonPointer(field.path); let cursor = result as Record<string, unknown>;
      for (const segment of segments.slice(0, -1)) { if (!cursor[segment] || typeof cursor[segment] !== "object") cursor[segment] = {}; cursor = cursor[segment] as Record<string, unknown>; }
      cursor[segments.at(-1)!] = field.component === "group" || field.repeatable ? [] : "";
    }
  }
  normalize(form.sections.flatMap(section => section.fields));
  return result;
}

function assign(target: Record<string, unknown>, pointer: string, value: unknown) { const segments = parseJsonPointer(pointer); let cursor = target; for (const segment of segments.slice(0, -1)) { if (!cursor[segment] || typeof cursor[segment] !== "object") cursor[segment] = {}; cursor = cursor[segment] as Record<string, unknown>; } if (segments.length) cursor[segments.at(-1)!] = value; }
function serialized(form: ResolvedForm, values: Record<string, unknown>) { const output = structuredClone(values); function flatten(fields: ResolvedForm["sections"][number]["fields"]) { for (const field of fields) { if (field.component === "group") { const groups = getJsonPointer(output, field.path); if (Array.isArray(groups)) assign(output, field.path, groups.map(item => { const group = item as Record<string, unknown>; const copy = { ...group }; for (const child of field.fields ?? []) if (child.repeatable) { const key = child.path.split("/").at(-1)!; if (Array.isArray(copy[key])) copy[key] = (copy[key] as { value: unknown }[]).map(entry => entry.value); } return copy; })); flatten(field.fields ?? []); } else if (field.repeatable) { const values = getJsonPointer(output, field.path); if (Array.isArray(values)) assign(output, field.path, values.map(entry => entry && typeof entry === "object" && "value" in entry ? (entry as { value: unknown }).value : entry)); } } } flatten(form.sections.flatMap(section => section.fields)); return output; }

export function CatalogingForm({ template, form, content, readOnly = false, workspaceId, revision }: {

  template: { id: string; version: string }; form: ResolvedForm; content?: Record<string, unknown>; readOnly?: boolean; workspaceId?: string; revision?: number;
}) {
  const methods = useForm({ defaultValues: defaults(form, content) });
  const router = useRouter();
  const [feedback, setFeedback] = useState<{ kind: "validation" | "publication" | "error"; message: string; issues?: { field: string; message: string }[] } | null>(null);
  async function runWorkspaceAction(action: typeof validateDraft | typeof publishDraft, kind: "validation" | "publication") {
    if (!workspaceId || revision === undefined) return;
    setFeedback(null);
    const payload = JSON.stringify(serialized(form, methods.getValues() as Record<string, unknown>));
    const result = await action(workspaceId, revision, payload);
    if (result.status === "ok") {
      if (kind === "validation") {
        const validation = result.data as { valid: boolean; errors: { field: string; message: string }[]; warnings: { field: string; message: string }[] };
        const issues = [...validation.errors, ...validation.warnings];
        for (const issue of validation.errors) {
          let fieldName = issue.field;
          try { fieldName = parseJsonPointer(issue.field).join("."); } catch { /* API may return a profile field identifier instead of a pointer. */ }
          methods.setError(fieldName, { type: "server", message: issue.message });
        }
        setFeedback({ kind, message: validation.valid ? "Catalogação válida." : "Há erros que impedem a publicação.", issues });
        router.refresh();
      } else {
        setFeedback({ kind, message: "Obra publicada com sucesso." });
        router.refresh();
      }
      return;
    }
    const detail = "detail" in result ? result.detail : undefined;
    const issues = detail && typeof detail === "object" && "errors" in detail && Array.isArray(detail.errors)
      ? detail.errors as { field: string; message: string }[] : undefined;
    setFeedback({ kind: "error", message: result.status === "precondition_failed" ? "A catalogação foi alterada em outra sessão. Atualize a página antes de continuar." : kind === "publication" ? "Não foi possível publicar a obra." : "Não foi possível validar a catalogação.", issues });
  }

  async function submit(values: Record<string, unknown>) {


    const data = new FormData();
    data.set("content_json", JSON.stringify(serialized(form, values)));


    if (!content) {
      data.set("profile_id", form.profile_id);
      data.set("profile_version", form.profile_version);
      data.set("template_id", template.id);
      data.set("template_version", template.version);

      await saveDraft(data);
    }
    else if (workspaceId && revision !== undefined) { data.set("workspace_id", workspaceId); data.set("revision", String(revision)); await updateDraft(data); }
  }

  const fields = form.sections.flatMap(section => section.fields);

  return <FormProvider {...methods}>
    <form onSubmit={methods.handleSubmit(submit)} className="space-y-4">
      {
        form.sections.map(
          section => <SectionRenderer key={section.id} section={section} readOnly={readOnly} />
        )
      }
      {!readOnly && (!content || workspaceId) &&
        <div className="flex flex-wrap gap-3">
          <button
            type="submit"
            disabled={methods.formState.isSubmitting || fields.some(f => !f.path)}
            className="rounded-lg border border-default px-4 py-2 font-medium disabled:opacity-50 cursor-pointer">
            {content ? "Atualizar rascunho" : "Salvar rascunho"}
          </button>
          {
            workspaceId && revision !== undefined &&
            <>
              <button
                type="button"
                onClick={() => void runWorkspaceAction(validateDraft, "validation")}
                className="rounded-lg border border-default px-4 py-2 font-medium">
                Validar catalogação
              </button>
              <button type="button" onClick={() => void runWorkspaceAction(publishDraft, "publication")} className="rounded-lg bg-blue-700 px-4 py-2 font-medium text-white">Publicar obra</button></>}</div>}
      {feedback && <div role="status" className="space-y-2 rounded-lg border border-default p-3"><p>{feedback.message}</p>{feedback.issues?.map((issue, index) => <p key={`${issue.field}:${index}`} className="text-sm"><strong>{issue.field || "Catalogação"}:</strong> {issue.message}</p>)}</div>}
    </form>
  </FormProvider>;
}
