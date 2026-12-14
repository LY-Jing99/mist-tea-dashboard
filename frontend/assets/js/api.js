export class ApiError extends Error {
  constructor(message, { status = 0, code = "NETWORK_ERROR", details = null } = {}) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

export async function apiGet(path, options = {}) {
  const response = await fetch(path, {
    headers: { Accept: "application/json" },
    ...options,
  });

  let body = null;
  try {
    body = await response.json();
  } catch {
    body = null;
  }

  if (!response.ok) {
    const error = body?.error ?? {};
    throw new ApiError(error.message || `请求失败（HTTP ${response.status}）`, {
      status: response.status,
      code: error.code || "HTTP_ERROR",
      details: error.details ?? null,
    });
  }

  return body;
}
