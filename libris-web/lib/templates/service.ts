import { publicApiFetch } from "../api/client";
import { ApiResult } from "../api/types";
import { Template, TemplateList } from "./types";

export async function listTemplates(entityType?: "work" | "instance" | "item"): Promise<ApiResult<TemplateList>> {
  return publicApiFetch<TemplateList>("/schema/templates", {
    query: { entity_type: entityType },
  });
}

export async function getTemplate(
  name: string,
  version?: string,
): Promise<ApiResult<Template>> {
  return publicApiFetch<Template>(
    version
      ? `/schema/templates/${encodeURIComponent(name)}/versions/${encodeURIComponent(version)}`
      : `/schema/templates/${encodeURIComponent(name)}`
  );
}
