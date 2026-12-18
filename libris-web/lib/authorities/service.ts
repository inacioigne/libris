import "server-only";

import { authenticatedApiFetch } from "@/lib/api/client";
import type { ApiResult } from "@/lib/api/types";
import type {
  AgentCreated, AgentCreateRequest, AgentDetail, AgentMatchRequest, AgentMatchResult,
  AgentRequestOptions, AgentResolveRequest, AgentResolveResponse, AgentSearchParams,
  AgentSearchResult, AgentUpdateRequest,
} from "./types";

import { isAuthorityId } from "./references";

const path = "/authorities/agents";
const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export async function searchAgents(
  params: AgentSearchParams = {}, options?: AgentRequestOptions,
): Promise<ApiResult<AgentSearchResult>> {
  const { q, class_uri, profile_id, scheme, identifier, status, limit, offset } = params;
  return authenticatedApiFetch<AgentSearchResult>(path, {
    query: { q, class_uri, profile_id, scheme, identifier, status, limit, offset },
    signal: options?.signal,
  });
}

export async function getAgent(
  agentId: string, options?: AgentRequestOptions,
): Promise<ApiResult<AgentDetail>> {
  if (!uuid.test(agentId)) return { status: "not_found", statusCode: 404 };
  return authenticatedApiFetch<AgentDetail>(`${path}/${encodeURIComponent(agentId)}`, {
    signal: options?.signal,
  });
}

export async function resolveAgents(
  ids: readonly string[], options?: AgentRequestOptions,
): Promise<ApiResult<AgentResolveResponse>> {
  const json: AgentResolveRequest = { ids: [...ids] };
  const result = await authenticatedApiFetch<AgentResolveResponse>(`${path}/resolve`, {
    method: "POST", json, signal: options?.signal,
  });
  if (result.status !== "ok") return result;
  const { data, statusCode } = result;
  if (!Array.isArray(data?.items) || !Array.isArray(data?.missing_ids) ||
      !data.items.every(item => item && isAuthorityId(item.id) &&
        typeof item.preferred_label === "string" && item.preferred_label.trim() &&
        typeof item.class_uri === "string" && typeof item.status === "string") ||
      !data.missing_ids.every(isAuthorityId)) {
    return { status: "error", statusCode, reason: "invalid_response" };
  }
  return result;
}

export async function createAgent(payload: AgentCreateRequest): Promise<ApiResult<AgentCreated>> {
  return authenticatedApiFetch<AgentCreated>(path, { method: "POST", json: payload });
}

export async function updateAgent(
  agentId: string, payload: AgentUpdateRequest, etag: string,
): Promise<ApiResult<void>> {
  if (!uuid.test(agentId)) return { status: "not_found", statusCode: 404 };
  return authenticatedApiFetch<void>(`${path}/${encodeURIComponent(agentId)}`, {
    method: "PUT", headers: { "If-Match": etag }, json: payload,
  });
}

export async function matchAgents(
  payload: AgentMatchRequest, options?: AgentRequestOptions,
): Promise<ApiResult<AgentMatchResult>> {
  return authenticatedApiFetch<AgentMatchResult>(`${path}/matches`, {
    method: "POST", json: payload, signal: options?.signal,
  });
}
