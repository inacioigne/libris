import "server-only";

import { publicApiFetch } from "../api/client";
import type { ApiResult } from "../api/types";
import type {
  CatalogingEntityType,
  CatalogingProfileList,
  CatalogingProfileVersion,
} from "./types";

function isRecord(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

function hasProfileFields(value: unknown): value is Record<string, unknown> {
  return (
    isRecord(value) &&
    typeof value.id === "string" &&
    typeof value.label === "string" &&
    (value.entity_type === "work" ||
      value.entity_type === "instance" ||
      value.entity_type === "item" ||
      value.entity_type === "agent")
  );
}

function isList(value: unknown): value is CatalogingProfileList {
  return (
    isRecord(value) &&
    Array.isArray(value.items) &&
    value.items.every(
      (item) =>
        hasProfileFields(item) && typeof item.recommended_version === "string",
    )
  );
}

function isVersion(value: unknown): value is CatalogingProfileVersion {
  return (
    hasProfileFields(value) &&
    typeof value.version === "string" &&
    Array.isArray(value.sections) &&
    value.sections.every(isRecord)
  );
}

function validate<T>(
  result: ApiResult<unknown>,
  matches: (data: unknown) => data is T,
): ApiResult<T> {
  if (result.status !== "ok") return result;
  if (!matches(result.data))
    return {
      status: "error",
      statusCode: result.statusCode,
      reason: "invalid_response",
    };
  return { ...result, data: result.data };
}

export async function listCatalogingProfiles({
  entityType,
}: { entityType?: CatalogingEntityType } = {}): Promise<
  ApiResult<CatalogingProfileList>
> {
  return validate(
    await publicApiFetch<unknown>("/cataloging-profiles", {
      query: { entity_type: entityType },
    }),
    isList,
  );
}

function encodeSegment(value: string): string | null {
  if (
    typeof value !== "string" ||
    !value.trim() ||
    value === "." ||
    value === ".."
  )
    return null;
  try {
    return encodeURIComponent(value);
  } catch {
    return null;
  }
}

export async function getCatalogingProfileVersion(
  profileId: string,
  version: string,
): Promise<ApiResult<CatalogingProfileVersion>> {
  const idSegment = encodeSegment(profileId);
  const versionSegment = encodeSegment(version);
  if (!idSegment || !versionSegment)
    return { status: "error", statusCode: null, reason: "configuration" };
  const path = `/cataloging-profiles/${idSegment}/versions/${versionSegment}`;
  return validate(await publicApiFetch<unknown>(path), isVersion);
}
