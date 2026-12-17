"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { validateSavedWorkspace } from "@/app/admin/workspaces/new/[template]/actions";

export function ValidateWorkspaceButton({ workspaceId }: { workspaceId: string }) {
  const router = useRouter();
  const [pending, setPending] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [resVal, setValidation] = useState<{ valid: boolean; errors: { field: string; message: string }[]; warnings: { field: string; message: string }[] } | null>(null);

  async function validate() {
    setPending(true);
    setMessage(null);
    try {
      const result = await validateSavedWorkspace(workspaceId);
      if (result.status === "ok") {
        const validation = result.data;
        setValidation(validation);
        const issueCount = validation.errors.length + validation.warnings.length;
        setMessage(validation.valid
          ? "Catalogação válida."
          : `Validação concluída com ${issueCount} ${issueCount === 1 ? "apontamento" : "apontamentos"}.`);
        router.refresh();
      } else if (result.status === "unauthenticated") {
        setMessage("Sessão expirada. Entre novamente para validar a catalogação.");
      } else {
        setMessage("Não foi possível validar a catalogação. Tente novamente.");
      }
    } catch {
      setMessage("Não foi possível validar a catalogação. Tente novamente.");
    } finally {
      setPending(false);
    }
  }

  return (
    <div className="flex flex-col items-start gap-2">
      <button
        type="button"
        onClick={() => void validate()}
        disabled={pending}
        className="rounded-lg border border-default px-4 py-2 font-medium disabled:opacity-50"
      >
        {pending ? "Validando…" : "Validar catalogação"}
      </button>
      {message && <p role="status" className="max-w-sm text-sm">{message}</p>}
      {resVal && <pre className="max-w-sm overflow-x-auto text-xs">{JSON.stringify(resVal, null, 2)}</pre>}
    </div>
  );
}
