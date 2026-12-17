"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { validateSavedWorkspace } from "@/app/admin/workspaces/new/[template]/actions";

export function ValidateWorkspaceButton({ workspaceId }: { workspaceId: string }) {
  const router = useRouter();
  const dialogRef = useRef<HTMLDialogElement>(null);
  const [pending, setPending] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [resVal, setValidation] = useState<{ valid: boolean; errors: { code: string; field: string; message: string }[]; warnings: { code: string; field: string; message: string }[] } | null>(null);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog || !resVal) return;
    dialog.showModal();
    return () => {
      if (dialog.open) dialog.close();
    };
  }, [resVal]);

  async function validate() {
    setPending(true);
    setMessage(null);
    try {
      const result = await validateSavedWorkspace(workspaceId);
      if (result.status === "ok") {
        const validation = result.data;
        setValidation(validation);
        setMessage(null);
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
      {resVal && (
        <dialog
          ref={dialogRef}
          aria-labelledby="validation-dialog-title"
          onClose={() => setValidation(null)}
          className="m-auto max-h-[min(85vh,48rem)] w-[min(92vw,42rem)] rounded-xl border border-default bg-background p-0 text-foreground shadow-xl backdrop:bg-black/50"
        >
          <div className="flex max-h-[min(85vh,48rem)] flex-col">
            <header className="border-b border-default px-6 py-4">
              <h2 id="validation-dialog-title" className="text-lg font-semibold">
                {resVal.valid ? "Catalogação válida" : "Resultado da validação"}
              </h2>
              <p className="mt-1 text-sm text-muted-foreground">
                {resVal.valid
                  ? "Nenhum campo inválido foi encontrado."
                  : `${resVal.errors.length + resVal.warnings.length} apontamento(s) encontrado(s).`}
              </p>
            </header>
            <div className="overflow-y-auto px-6 py-4">
              {resVal.errors.length > 0 && (
                <section aria-labelledby="validation-errors-title">
                  <h3 id="validation-errors-title" className="font-medium text-red-700">Erros ({resVal.errors.length})</h3>
                  <ul className="mt-3 space-y-3">
                    {resVal.errors.map((issue, index) => (
                      <li key={`error-${index}`} className="rounded-lg border border-default p-3">
                        <p className="break-all font-mono text-sm">{issue.field || "/"}</p>
                        <p className="mt-1 text-sm">{issue.message}</p>
                      </li>
                    ))}
                  </ul>
                </section>
              )}
              {resVal.warnings.length > 0 && (
                <section aria-labelledby="validation-warnings-title" className={resVal.errors.length ? "mt-6" : ""}>
                  <h3 id="validation-warnings-title" className="font-medium">Avisos ({resVal.warnings.length})</h3>
                  <ul className="mt-3 space-y-3">
                    {resVal.warnings.map((issue, index) => (
                      <li key={`warning-${index}`} className="rounded-lg border border-default p-3">
                        <p className="break-all font-mono text-sm">{issue.field || "/"}</p>
                        <p className="mt-1 text-sm">{issue.message}</p>
                      </li>
                    ))}
                  </ul>
                </section>
              )}
            </div>
            <footer className="flex justify-end border-t border-default px-6 py-4">
              <button
                type="button"
                autoFocus
                onClick={() => dialogRef.current?.close()}
                className="rounded-lg border border-default px-4 py-2 font-medium"
              >
                Fechar
              </button>
            </footer>
          </div>
        </dialog>
      )}
    </div>
  );
}
