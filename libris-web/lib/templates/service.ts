import { publicApiFetch } from "../api/client";
import { ApiResult } from "../api/types";
import { Template, TemplateList } from "./types";

export async function listTemplates(): Promise<ApiResult<TemplateList>> {

  return await publicApiFetch<TemplateList>("/cataloging-templates");
}

export async function getTemplate(
  name: string
): Promise<ApiResult<Template>> {
  return publicApiFetch<Template>(
    `/cataloging-templates/${encodeURIComponent(name)}`
  );
}