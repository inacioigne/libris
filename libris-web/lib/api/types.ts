export type ApiResponseMetadata = {
  statusCode: number;
  etag: string | null;
  location: string | null;
};

export type ApiSuccess<T> = {
  status: "ok";
  data: T;
} & ApiResponseMetadata;

export type ApiUnauthenticated = { status: "unauthenticated"; statusCode: 401 };
export type ApiForbidden = { status: "forbidden"; statusCode: 403 };
export type ApiNotFound = { status: "not_found"; statusCode: 404 };
export type ApiConflict = { status: "conflict"; statusCode: 409; detail?: unknown };
export type ApiPreconditionFailed = { status: "precondition_failed"; statusCode: 412; detail?: unknown };
export type ApiValidationError = { status: "validation_error"; statusCode: 422; detail?: unknown };
export type ApiPreconditionRequired = { status: "precondition_required"; statusCode: 428; detail?: unknown };
export type ApiError = {
  detail?: unknown;
  status: "error";
  statusCode: number | null;
  reason: "http" | "network" | "timeout" | "aborted" | "invalid_response" | "configuration";
};

export type ApiFailure =
  | ApiUnauthenticated
  | ApiForbidden
  | ApiNotFound
  | ApiConflict
  | ApiPreconditionFailed
  | ApiValidationError
  | ApiPreconditionRequired
  | ApiError;

export type ApiResult<T> = ApiSuccess<T> | ApiFailure;

export type ApiQueryValue = string | number | boolean | null | undefined;
export type ApiRequestOptions = {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  query?: Record<string, ApiQueryValue>;
  headers?: HeadersInit;
  json?: unknown;
  signal?: AbortSignal;
  timeoutMs?: number;
};
