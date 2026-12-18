import Link from "next/link";
import { authorityPath } from "@/lib/authorities/admin";

export const buttonClass = "inline-block rounded-lg bg-teal-700 px-4 py-2 font-medium text-white hover:bg-teal-800 disabled:opacity-50 dark:bg-teal-800 dark:hover:bg-teal-700";

export function AgentStatusBadge({ status }: { status: string }) {
  return <span className="inline-block rounded-full border border-default px-2 py-0.5 text-sm">
    {status === "active" ? "Ativa" : status === "inactive" ? "Inativa" : status}
  </span>;
}

export function AgentProblem({ error, code, returnTo }: { error: string; code?: string; returnTo: string }) {
  return <div role="alert" className="rounded-lg border border-default p-4">
    <p>{error}</p>
    {code === "unauthenticated" && <a className="underline" href={"/api/auth/login?returnTo=" + encodeURIComponent(returnTo)}>
      Entrar novamente
    </a>}
  </div>;
}

export function AuthorityBack() {
  return <Link href={authorityPath} className="underline">Voltar para autoridades</Link>;
}
