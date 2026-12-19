import type { ResolvedField } from "@/lib/templates/resolve";
import { emptyRow } from "./emptyRow";

export function groupRowCount(field: ResolvedField): number {
  const requested = field.initialRows ?? 0;
  if (!Number.isInteger(requested) || requested < 0) return 0;
  const availableMaximum = field.maxOccurs ?? Number.POSITIVE_INFINITY;
  const maximum = Math.min(availableMaximum, field.repeatable ? Number.POSITIVE_INFINITY : 1);
  return typeof maximum === "number" ? Math.min(requested, maximum) : requested;
}

export function buildGroupDefaults(field: ResolvedField, includeInitialRows = true): Record<string, unknown>[] {
  return Array.from({ length: includeInitialRows ? groupRowCount(field) : 0 }, () => emptyRow(field, includeInitialRows));
}
