"use server";
import { searchAgents, resolveAgents } from "@/lib/authorities/service";
import { isAuthorityId } from "@/lib/authorities/references";
import type { ApiResult } from "@/lib/api/types";

function present<T>(result: ApiResult<T>) {
  if (result.status === "ok") return { data: result.data } as const;
  const messages: Record<string, string> = {
    unauthenticated: "Sessão expirada. Entre novamente para continuar.",
    forbidden: "Usuário sem permissão para consultar autoridades.",
    validation_error: "Pesquisa ou referência inválida.", timeout: "Tempo limite excedido.",
    network: "Falha de comunicação.", aborted: "Requisição cancelada.",
    invalid_response: "Resposta inválida da API.",
  };
  const code = result.status === "error" ? result.reason : result.status;
  return { error: messages[code] ?? "Não foi possível consultar autoridades.", code } as const;
}

export async function searchAuthorityAgents(query: string) {
  const q = typeof query === "string" ? query.trim() : "";
  if (q.length < 2 || q.length > 300) return { error: "Pesquisa inválida.", code: "validation_error" } as const;
  return present(await searchAgents({ q, status: "active", limit: 15, offset: 0 }));
}

export async function resolveAuthorityAgents(ids: string[]) {
  if (!Array.isArray(ids) || !ids.length || ids.length > 100 || !ids.every(isAuthorityId))
    return { error: "Referências inválidas.", code: "validation_error" } as const;
  return present(await resolveAgents(ids));
}
