import type { AgentCreateRequest } from "./types";
import type { ResolvedForm } from "@/lib/templates/resolve";
import { serialized } from "@/lib/forms/serialization";

export const quickAgentTypes = {
  person: { label: "Pessoa", template: "person-quick", profile: "agent-person" },
  organization: { label: "Organização", template: "organization-quick", profile: "agent-organization" },
};

export type QuickAgentType = keyof typeof quickAgentTypes;

export function isQuickAgentType(value: unknown): value is QuickAgentType {
  return typeof value === "string" && Object.hasOwn(quickAgentTypes, value);
}

function omitEmptyFields(value: unknown): unknown {
  if (Array.isArray(value)) return value.map(omitEmptyFields);
  if (value && typeof value === "object") {
    return Object.fromEntries(Object.entries(value)
      .filter(([, field]) => field !== null && field !== undefined && field !== "")
      .map(([key, field]) => [key, omitEmptyFields(field)]));
  }
  return value;
}

export function quickAgentRequest(form: ResolvedForm, values: Record<string, unknown>): AgentCreateRequest {
  return {
    profile_id: form.profile_id,
    profile_version: form.profile_version,
    // Values originate only from the resolved agent form; the API validates the document.
    data: omitEmptyFields(serialized(form, values)) as AgentCreateRequest["data"],
  };
}
