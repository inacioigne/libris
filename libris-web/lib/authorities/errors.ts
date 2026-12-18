import type { ApiResult } from "@/lib/api/types";

export type AgentValidationIssue = { code: string; field: string; message: string };
export type AgentErrorDetail = {
  code: string;
  message: string;
  issues?: AgentValidationIssue[] | null;
};

function hasCodeAndMessage(value: unknown): value is { code: string; message: string } {
  return typeof value === "object" && value !== null && !Array.isArray(value)
    && "code" in value && typeof value.code === "string"
    && "message" in value && typeof value.message === "string";
}

function isIssue(value: unknown): value is AgentValidationIssue {
  return hasCodeAndMessage(value) && "field" in value && typeof value.field === "string";
}

export function isAgentErrorDetail(value: unknown): value is AgentErrorDetail {
  return hasCodeAndMessage(value) && (!("issues" in value) || value.issues == null
    || (Array.isArray(value.issues) && value.issues.every(isIssue)));
}

export function getAgentErrorDetail(result: ApiResult<unknown>): AgentErrorDetail | undefined {
  return "detail" in result && isAgentErrorDetail(result.detail) ? result.detail : undefined;
}

export function getAgentValidationIssues(result: ApiResult<unknown>): AgentValidationIssue[] {
  return getAgentErrorDetail(result)?.issues ?? [];
}

export function adminAgentFailure(result: import("@/lib/api/types").ApiFailure, writing = false) {
  const code = result.status === "error"
    ? (result.statusCode === 400 ? "bad_request" : result.reason)
    : result.status;
  const messages: Record<string, string> = {
    bad_request: "Requisição inválida.",
    unauthenticated: "Sessão expirada. Entre novamente para continuar.",
    forbidden: "Você não tem permissão para esta operação.",
    not_found: "A autoridade não existe.",
    conflict: "Não foi possível salvar por um conflito com os dados existentes.",
    precondition_failed: "Outra sessão modificou o registro. Suas alterações ainda não foram salvas.",
    validation_error: "Revise os dados indicados no formulário.",
    precondition_required: "A revisão original (ETag) é necessária para editar.",
    network: "Falha de comunicação com a API.",
    timeout: "Tempo limite de comunicação excedido.",
    invalid_response: "Resposta inesperada da API.",
  };
  const detail = getAgentErrorDetail(result);
  const raw = "detail" in result ? result.detail : undefined;
  const bodyIssues: AgentValidationIssue[] = result.status === "validation_error" && Array.isArray(raw)
    ? raw.flatMap(issue => {
      if (!issue || !Array.isArray(issue.loc) || issue.loc[0] !== "body" || typeof issue.msg !== "string") return [];
      const pointer = issue.loc.slice(1).map((segment: unknown) => String(segment).replace(/~/g, "~0").replace(/\//g, "~1")).join("/");
      return [{ field: "/" + pointer, message: issue.msg, code: "invalid_request" }];
    }) : [];
  const uncertain = writing && result.status === "error" && code !== "bad_request";
  return {
    code,
    error: (code === "precondition_failed" ? messages[code] : detail?.message ?? messages[code] ?? "Não foi possível concluir a operação.")
      + (uncertain ? " Não foi possível confirmar a gravação. Consulte o registro antes de repetir." : ""),
    issues: detail?.issues ?? bodyIssues,
  };
}
