"use client";

import { useId, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { MdDeleteOutline } from "react-icons/md";
import { deleteSavedWorkspace } from "@/app/admin/workspaces/actions";

export function DeleteWorkspaceButton({ workspaceId, title, redirectToList = false }: {
  workspaceId: string;
  title?: string | null;
  redirectToList?: boolean;
}) {
  const router = useRouter();
  const dialogRef = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  const descriptionId = useId();
  const [pending, setPending] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  async function remove() {
    if (pending) return;
    setPending(true);
    setMessage(null);
    try {
      const result = await deleteSavedWorkspace(workspaceId);
      if (result.status === "ok" || result.status === "not_found") {
        dialogRef.current?.close();
        if (redirectToList) router.replace("/admin/workspaces");
        router.refresh();
      } else {
        setMessage(result.status === "unauthenticated"
          ? "Sessão expirada. Entre novamente para excluir."
          : result.status === "conflict"
            ? "Workspaces publicados não podem ser excluídos."
            : "Não foi possível excluir o workspace. Tente novamente.");
      }
    } catch {
      setMessage("Não foi possível excluir o workspace. Tente novamente.");
    } finally {
      setPending(false);
    }
  }

  return <div className="flex flex-col items-start gap-2">
    <button
      type="button"
      disabled={pending}
      onClick={() => { setMessage(null); dialogRef.current?.showModal(); }}
      aria-label={`Excluir ${title ?? "workspace sem título"}`}
      className="cursor-pointer inline-flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm font-medium text-red-700 hover:bg-red-100 focus:outline-none focus:ring-4 focus:ring-red-100 disabled:opacity-50 dark:border-red-900/50 dark:bg-red-950/30 dark:text-red-300 dark:hover:bg-red-950/50 dark:focus:ring-red-900/40">
      <MdDeleteOutline className="text-lg" aria-hidden="true" />
      {pending ? "Excluindo…" : "Excluir"}
    </button>
    <dialog
      ref={dialogRef}
      aria-labelledby={titleId}
      aria-describedby={descriptionId}
      onCancel={(event) => { if (pending) event.preventDefault(); }}
      className="m-auto w-[min(92vw,28rem)] rounded-xl border border-default bg-background p-6 text-foreground shadow-xl backdrop:bg-black/50"
    >
      <h2 id={titleId} className="text-lg font-semibold">Confirmar exclusão</h2>
      <p id={descriptionId} className="mt-3 text-sm">
        Excluir {title ?? "este workspace"}? Esta ação não pode ser desfeita.
      </p>
      {message && <p role="alert" className="mt-3 text-sm text-red-700 dark:text-red-300">{message}</p>}
      <div className="mt-6 flex justify-end gap-2">
        <button type="button" autoFocus disabled={pending}
          onClick={() => dialogRef.current?.close()}
          className="cursor-pointer rounded-lg border border-default px-4 py-2 font-medium disabled:opacity-50">
          Cancelar
        </button>
        <button type="button" disabled={pending} onClick={() => void remove()}
          className="cursor-pointer rounded-lg bg-red-700 px-4 py-2 font-medium text-white hover:bg-red-800 disabled:opacity-50">
          {pending ? "Excluindo…" : "Excluir workspace"}
        </button>
      </div>
    </dialog>
  </div>;
}
