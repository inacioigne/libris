import "server-only";

import { getProfileVersion } from "@/lib/profiles/service";
import { getTemplate } from "@/lib/templates/service";
import { resolveTemplate, type ResolvedForm } from "@/lib/templates/resolve";
import { agentTemplateVersion } from "./admin";
import { adminAgentFailure } from "./errors";

type FormResult = { form: ResolvedForm; error?: never; code?: never }
  | { form?: never; error: string; code: string };

export async function loadAgentForm(profile: string, version: string, classUri?: string): Promise<FormResult> {
  const config = agentTemplateVersion(profile, version, classUri);
  const unavailable = { error: "Não há um formulário completo compatível com esta versão do profile.", code: "unavailable" };
  if (!config) return unavailable;
  const [template, definition] = await Promise.all([
    getTemplate(config.template, config.version),
    getProfileVersion(profile, version),
  ]);
  if (template.status !== "ok") return template.status === "not_found" ? unavailable : adminAgentFailure(template);
  if (definition.status !== "ok") return definition.status === "not_found" ? unavailable : adminAgentFailure(definition);
  if (template.data?.id !== config.template || template.data.version !== config.version
      || definition.data?.id !== profile || definition.data.version !== version) return unavailable;
  try {
    return { form: resolveTemplate(template.data, definition.data) };
  } catch {
    return unavailable;
  }
}
