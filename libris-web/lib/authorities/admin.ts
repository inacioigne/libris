import type { AgentMatchResult, AgentSearchParams } from "./types";

const bibframe = "http://id.loc.gov/ontologies/bibframe/";
export const agentTypes = {
  person: {
    label: "Pessoa", description: "Identificação de pessoas e das formas autorizadas e variantes de seus nomes.",
    classUri: bibframe + "Person", profile: "agent-person", template: "person-default",
    versions: { "1.0.0": "1.0.0" }, current: "1.0.0",
  },
  organization: {
    label: "Organização", description: "Identificação de instituições, entidades coletivas e organizações.",
    classUri: bibframe + "Organization", profile: "agent-organization", template: "organization-default",
    versions: { "1.0.0": "1.0.0" }, current: "1.0.0",
  },
} as const;

export const authorityPath = "/admin/authority";

export function agentType(value: string) {
  return Object.hasOwn(agentTypes, value) ? agentTypes[value as keyof typeof agentTypes] : undefined;
}

export function agentTemplateVersion(profile: string | null, version: string | null, classUri?: string) {
  const config = Object.values(agentTypes).find(type => type.profile === profile && (!classUri || type.classUri === classUri));
  const versions: Record<string, string> | undefined = config?.versions;
  return config && version && versions && Object.hasOwn(versions, version)
    ? { template: config.template, version: versions[version] } : undefined;
}

type Query = Record<string, string | string[] | undefined>;
export function agentSearchQuery(query: Query) {
  const value = (key: string) => typeof query[key] === "string" ? query[key].trim() : "";
  const number = (key: string, fallback: number, min: number, max: number) => {
    const raw = value(key);
    const parsed = Number(raw);
    return /^\d+$/.test(raw) && Number.isSafeInteger(parsed) && parsed >= min && parsed <= max ? parsed : fallback;
  };
  const scheme = value("scheme");
  const identifier = value("identifier");
  const status = value("status");
  const base: AgentSearchParams = {
    q: value("q").slice(0, 300) || undefined,
    class_uri: value("class_uri") || undefined,
    profile_id: value("profile_id") || undefined,
    status: status === "active" || status === "inactive" ? status : "all",
    limit: number("limit", 20, 1, 100),
    offset: number("offset", 0, 0, Number.MAX_SAFE_INTEGER),
  };
  const params: AgentSearchParams = scheme && identifier ? { ...base, scheme, identifier } : base;
  return { params, scheme, identifier, incompleteIdentifier: Boolean(scheme) !== Boolean(identifier) };
}

export function agentSearchHref(params: AgentSearchParams) {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) if (value !== undefined) query.set(key, String(value));
  return authorityPath + "?" + query.toString();
}

export function blocksAgentWrite(result: AgentMatchResult) {
  return result.has_conflicts || result.items.some(item => item.blocking);
}

export function needsAgentReview(result: AgentMatchResult) {
  return result.has_matches || result.has_more || result.items.length > 0 || blocksAgentWrite(result);
}
