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
