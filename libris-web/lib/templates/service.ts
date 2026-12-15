import { publicApiFetch } from "../api/client";
import { ApiResult } from "../api/types";
import { TemplateList } from "./types";

export async function listTemplates(): Promise<ApiResult<TemplateList>> {

  return await publicApiFetch<TemplateList>("/cataloging-templates");
}