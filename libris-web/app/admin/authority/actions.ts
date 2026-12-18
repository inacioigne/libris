"use server";

import { createHash } from "node:crypto";
import { revalidatePath } from "next/cache";
import { agentTemplateVersion, authorityPath, blocksAgentWrite, needsAgentReview } from "@/lib/authorities/admin";
import { adminAgentFailure, type AgentValidationIssue } from "@/lib/authorities/errors";
import { isAuthorityId } from "@/lib/authorities/references";
import { createAgent, getAgent, matchAgents, updateAgent } from "@/lib/authorities/service";
import type { AgentCreateRequest, AgentMatchResult, AgentUpdateRequest } from "@/lib/authorities/types";

type EditTarget = { id: string; etag: string };
type SaveResult =
  | { error: string; code: string; issues?: AgentValidationIssue[]; review?: never; token?: never; id?: never }
  | { review: AgentMatchResult; token: string; error?: never; code?: never; issues?: never; id?: never }
  | { id: string; refreshed: boolean; error?: never; code?: never; issues?: never; review?: never; token?: never };

const invalid = { error: "Informe um documento e um profile de agente válidos.", code: "bad_request" };
const object = (value: unknown) => value !== null && typeof value === "object" && !Array.isArray(value);

export async function saveAdminAgent(
  payload: AgentUpdateRequest, target?: EditTarget, confirmation?: string,
): Promise<SaveResult> {
  const data = payload?.data;
  if (!agentTemplateVersion(payload?.profile_id, payload?.profile_version) || !object(data)
      || typeof data.preferred_label !== "string"
      || (data.sort_label !== null && typeof data.sort_label !== "string")
      || !object(data.content) || !Array.isArray(data.labels) || !Array.isArray(data.identifiers)) return invalid;

  if (!data.preferred_label.trim()) {
    const error = "Informe o nome autorizado.";
    return { error, code: "validation_error", issues: [{ field: "/data/preferred_label", code: "required", message: error }] };
  }
  const request = { profile_id: payload.profile_id, profile_version: payload.profile_version, data };
  if (target !== undefined) {
    if (!isAuthorityId(target?.id)) return invalid;
    if (!target.etag) return adminAgentFailure({ status: "precondition_required", statusCode: 428 });
    if (typeof target.etag !== "string" || !/^"[1-9]\d*"$/.test(target.etag)) return invalid;
    const current = await getAgent(target.id);
    if (current.status !== "ok") return adminAgentFailure(current);
    if (current.etag !== target.etag) return adminAgentFailure({ status: "precondition_failed", statusCode: 412 });
    const agent = current.data;
    if (agent.status !== "active" || agent.profile_id !== request.profile_id || agent.profile_version !== request.profile_version
        || !agentTemplateVersion(agent.profile_id, agent.profile_version, agent.class_uri)) {
      return { error: "Esta autoridade não pode ser editada com este profile.", code: "conflict" };
    }
  }

  const matches = await matchAgents({ ...request, ...(target ? { exclude_id: target.id } : {}) });
  if (matches.status !== "ok") return adminAgentFailure(matches);
  const review = matches.data;
  if (!review || !Array.isArray(review.items) || typeof review.has_conflicts !== "boolean"
      || typeof review.has_matches !== "boolean" || typeof review.has_more !== "boolean") {
    return adminAgentFailure({ status: "error", statusCode: matches.statusCode, reason: "invalid_response" });
  }
  const token = createHash("sha256").update(JSON.stringify([request, target, review])).digest("hex");
  if (blocksAgentWrite(review) || (needsAgentReview(review) && token !== confirmation)) return { review, token };

  if (target) {
    const updated = await updateAgent(target.id, request, target.etag);
    if (updated.status !== "ok") return adminAgentFailure(updated, true);
    const fresh = await getAgent(target.id);
    revalidatePath(authorityPath);
    revalidatePath(authorityPath + "/" + target.id);
    return {
      id: target.id,
      refreshed: fresh.status === "ok",
    };
  }

  // The API validates the label types against the selected profile.
  const created = await createAgent(request as AgentCreateRequest);
  if (created.status !== "ok") return adminAgentFailure(created, true);
  if (!isAuthorityId(created.data?.id)) {
    return adminAgentFailure({ status: "error", statusCode: created.statusCode, reason: "invalid_response" }, true);
  }
  revalidatePath(authorityPath);
  return { id: created.data.id, refreshed: true };
}
