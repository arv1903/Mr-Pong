/** Client codes: network_error (status 0), invalid_response, http_error, unauthorized. Server codes pass through. */
export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    readonly detail: string,
  ) {
    super(`${code}: ${detail}`);
    this.name = "ApiError";
  }
}
