/** Decode a JSON Pointer (RFC 6901) into its object/array path segments. */
export function parseJsonPointer(pointer: string): string[] {
  if (pointer === "") return [];
  if (!pointer.startsWith("/")) throw new Error("JSON Pointer must be empty or start with '/'.");
  return pointer.slice(1).split("/").map((segment) => {
    if (/~(?![01])/u.test(segment)) throw new Error("Invalid escape in JSON Pointer.");
    return segment.replace(/~1/g, "/").replace(/~0/g, "~");
  });
}

export function getJsonPointer(value: unknown, pointer: string): unknown {
  return parseJsonPointer(pointer).reduce<unknown>((current, segment) => {
    if (current === null || typeof current !== "object") return undefined;
    if (Array.isArray(current)) {
      if (!/^(0|[1-9]\d*)$/u.test(segment)) return undefined;
      return current[Number(segment)];
    }
    return Object.prototype.hasOwnProperty.call(current, segment)
      ? (current as Record<string, unknown>)[segment]
      : undefined;
  }, value);
}

export function setJsonPointer<T>(value: T, pointer: string, nextValue: unknown): T {
  const segments = parseJsonPointer(pointer);
  if (!segments.length) return nextValue as T;
  let current: unknown = value;
  for (const segment of segments.slice(0, -1)) {
    if (current === null || typeof current !== "object") throw new Error(`Cannot traverse JSON Pointer segment '${segment}'.`);
    current = Array.isArray(current)
      ? current[Number(segment)]
      : (current as Record<string, unknown>)[segment];
  }
  if (current === null || typeof current !== "object") throw new Error("JSON Pointer parent does not exist.");
  const leaf = segments.at(-1)!;
  if (Array.isArray(current)) {
    if (!/^(0|[1-9]\d*)$/u.test(leaf)) throw new Error("JSON Pointer array index is invalid.");
    current[Number(leaf)] = nextValue;
  } else {
    (current as Record<string, unknown>)[leaf] = nextValue;
  }
  return value;
}
