"use client";
import { useForm, FormProvider } from "react-hook-form";
import type { ResolvedForm } from "@/lib/templates/resolve";
import { AuthorityProvider } from "./authorities/AuthorityProvider";
import { SectionRenderer } from "./SectionRenderer";
import { saveDraft, updateDraft } from "@/app/admin/workspaces/new/[template]/actions";
import { publishDraft, validateDraft } from "@/app/admin/workspaces/new/[template]/actions";
import { getJsonPointer, parseJsonPointer } from "@/lib/json-pointer";
import { useState } from "react";
import { useRouter } from "next/navigation";

function transform(form: ResolvedForm, document: Record<string, unknown>, forEditing: boolean) {
  const output = structuredClone(document);
  function visit(fields: ResolvedForm["sections"][number]["fields"], scope: Record<string, unknown>, parent: string) {
    for (const field of fields) {
      const pointer = field.path.slice(parent.length);
      const value = getJsonPointer(scope, pointer);
      if (field.fields) {
        for (const row of Array.isArray(value) ? value : [value]) {
          if (row && typeof row === "object") visit(field.fields, row as Record<string, unknown>, field.path);
        }
      } else if (field.repeatable && Array.isArray(value)) {
        assign(scope, pointer, value.map(item => {
          const wrapped = item !== null && typeof item === "object" && "value" in item;
          if (forEditing) return wrapped ? item : { value: item };
          return wrapped ? item.value : item;
        }));
      } else if (forEditing && value === undefined) {
        assign(scope, pointer, field.repeatable ? [] : "");
      }
    }
  }
  for (const section of form.sections) visit(section.fields, output, "");
  return output;
}

function assign(scope: Record<string, unknown>, pointer: string, value: unknown) {
  const segments = parseJsonPointer(pointer);
  for (const key of segments.slice(0, -1)) {
    if (!scope[key] || typeof scope[key] !== "object") scope[key] = {};
    scope = scope[key] as Record<string, unknown>;
  }
  scope[segments.at(-1)!] = value;
}

function defaults(form: ResolvedForm, initial?: Record<string, unknown>) {
  return transform(form, initial ?? {}, true);
}
function serialized(form: ResolvedForm, values: Record<string, unknown>) {
  return transform(form, values, false);
}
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

  return <FormProvider {...methods}><AuthorityProvider form={form} content={content}>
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
  </AuthorityProvider></FormProvider>;
}
