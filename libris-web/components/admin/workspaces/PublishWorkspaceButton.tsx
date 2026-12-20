"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { publishDraft } from "@/app/admin/workspaces/new/[template]/actions";

type Props = { workspaceId: string; valid: boolean; disabled?: boolean };

export function PublishWorkspaceButton({ workspaceId, valid, disabled = false }: Props) {
  const router = useRouter();
  const [pending, setPending] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [issues, setIssues] = useState<{ field: string; message: string }[]>([]);

  async function publish() {
    if (!valid || disabled || pending) return;
    setPending(true);
    setMessage(null);
    setIssues([]);
    try {
      const result = await publishDraft(workspaceId);
      if (result.status === "ok") {
        setMessage("Obra publicada com sucesso.");
        router.refresh();
      } else {
        setMessage(result.status === "precondition_failed"
          ? "A catalogação foi alterada em outra sessão. Atualize a página antes de continuar."
          : "Não foi possível publicar a obra.");
        const detail = "detail" in result ? result.detail : undefined;
        if (detail && typeof detail === "object" && "errors" in detail && Array.isArray(detail.errors)) {
          setIssues(detail.errors as { field: string; message: string }[]);
        }
      }
    } catch {
      setMessage("Não foi possível publicar a obra. Atualize a página antes de tentar novamente.");
    } finally {
      setPending(false);
    }
  }

  return <div className="flex flex-col items-start gap-2">
    <button type="button" disabled={pending || !valid || disabled} onClick={() => void publish()}
      className="rounded-lg bg-blue-700 px-4 py-2 font-medium text-white disabled:opacity-50">
      {pending ? "Publicando…" : "Publicar obra"}
    </button>
    {message && <div role="status" className="max-w-sm space-y-2 text-sm">
      <p>{message}</p>
      {issues.map((issue, index) => <p key={index}><strong>{issue.field || "Catalogação"}:</strong> {issue.message}</p>)}
    </div>}
  </div>;
}
