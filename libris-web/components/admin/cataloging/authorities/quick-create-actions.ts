"use server";

import { createAgent, matchAgents } from "@/lib/authorities/service";
import { getAgentErrorDetail, type AgentValidationIssue } from "@/lib/authorities/errors";
import { isAuthorityId } from "@/lib/authorities/references";
import { isQuickAgentType, quickAgentTypes } from "@/lib/authorities/quick-create";
import { getProfileVersion } from "@/lib/profiles/service";
import { getTemplate } from "@/lib/templates/service";
import { resolveTemplate } from "@/lib/templates/resolve";
import type { ApiResult } from "@/lib/api/types";
import type { AgentCreateRequest, AgentReference } from "@/lib/authorities/types";

const messages: Record<string, string> = {
  unauthenticated: "Sessão expirada. Entre novamente para continuar.",
  forbidden: "Você não tem permissão para esta operação.",
  timeout: "Tempo limite excedido.",
  network: "Falha de comunicação.",
  invalid_response: "Resposta inesperada da API.",
  conflict: "Já existe uma autoridade com este identificador.",
  validation_error: "Dados do agente inválidos.",
  not_found: "Profile ou template indisponível.",
};

function requestIssues(detail: unknown): AgentValidationIssue[] {
  if (!Array.isArray(detail)) return [];
  return detail.flatMap(issue => {
    if (!issue || !Array.isArray(issue.loc) || issue.loc[0] !== "body" || typeof issue.msg !== "string") return [];
    const field = issue.loc.slice(1).map((segment: unknown) => String(segment).replace(/~/g, "~0").replace(/\//g, "~1")).join("/");
    return [{ field: "/" + field, message: issue.msg, code: "invalid_request" }];
  });
}

function failure<T>(result: Exclude<ApiResult<T>, { status: "ok" }>) {
  const code = result.status === "error" ? result.reason : result.status;
  const detail = getAgentErrorDetail(result);
  return { error: detail?.message ?? messages[code] ?? "Não foi possível concluir a operação.",
    code, issues: detail?.issues ?? (result.status === "validation_error" ? requestIssues(result.detail) : []) };
}

export async function loadQuickAgentForm(type: unknown) {
  if (!isQuickAgentType(type)) return { error: "Tipo de agente não suportado." };
  const config = quickAgentTypes[type];
  const template = await getTemplate(config.template);
  if (template.status !== "ok") return failure(template);
  try {
    const id = template.data.profile_id ?? template.data.profile?.id;
    const version = template.data.profile_version ?? template.data.profile?.version;
    if (template.data.id !== config.template || id !== config.profile || !version) {
      return { error: "Template rápido incompatível." };
    }
    const profile = await getProfileVersion(id, version);
    if (profile.status !== "ok") return failure(profile);
    return { data: resolveTemplate(template.data, profile.data) };
  } catch {
    return { error: "Não foi possível resolver o template rápido." };
  }
}

function validRequest(payload: AgentCreateRequest) {
  return payload && Object.values(quickAgentTypes).some(config => config.profile === payload.profile_id)
    && typeof payload.profile_version === "string" && !!payload.profile_version.trim()
    && payload.data && typeof payload.data === "object" && !Array.isArray(payload.data)
    && typeof payload.data.preferred_label === "string" && !!payload.data.preferred_label.trim();
}

function validReference(value: AgentReference) {
  return value && typeof value.id === "string" && isAuthorityId(value.id)
    && typeof value.preferred_label === "string" && typeof value.class_uri === "string"
    && typeof value.status === "string";
}

function invalidRequest() {
  const error = "Informe um nome autorizado e um profile de agente válido.";
  return { error, code: "validation_error", issues: [{ field: "/data/preferred_label", code: "invalid", message: error }] };
}

export async function matchQuickAgent(payload: AgentCreateRequest) {
  if (!validRequest(payload)) return invalidRequest();
  const { profile_id, profile_version, data: document } = payload;
  const result = await matchAgents({ profile_id, profile_version, data: document });
  if (result.status !== "ok") return failure(result);
  const data = result.data;
  if (!data || typeof data.has_matches !== "boolean" || typeof data.has_conflicts !== "boolean"
    || typeof data.has_more !== "boolean" || !Array.isArray(data.items)
    || !data.items.every(item => validReference(item) && ["high", "possible", "conflict"].includes(item.level)
      && typeof item.blocking === "boolean" && Array.isArray(item.reasons)
      && item.reasons.every(reason => reason && typeof reason.message === "string"))) {
    return { error: messages.invalid_response, code: "invalid_response", issues: [] };
  }
  return { data };
}

export async function createQuickAgent(payload: AgentCreateRequest) {
  if (!validRequest(payload)) return invalidRequest();
  const { profile_id, profile_version, data } = payload;
  const result = await createAgent({ profile_id, profile_version, data });
  if (result.status !== "ok") return failure(result);
  if (!validReference(result.data) || result.data.type !== "agent" || !Number.isInteger(result.data.current_revision)) {
    return { error: messages.invalid_response, code: "invalid_response", issues: [] };
  }
  return { data: result.data };
}
