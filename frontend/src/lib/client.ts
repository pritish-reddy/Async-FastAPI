export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
  ) {
    super(message);
  }
}
export async function request<T>(
  path: string,
  method = "GET",
  body?: unknown,
  token?: string,
): Promise<T> {
  const headers = new Headers();
  if (token) headers.set("Authorization", "Bearer " + token);
  if (method !== "GET") headers.set("X-CSRF-Protection", "1");
  if (body !== undefined) headers.set("Content-Type", "application/json");
  const response = await fetch("/api" + path, {
    method,
    headers,
    body: JSON.stringify(body),
    cache: "no-store",
  });
  if (response.status === 204) return undefined as T;
  const data = await response.json().catch(() => null);
  if (!response.ok || !data) {
    const detail = data?.detail;
    const reason = Array.isArray(detail)
      ? detail.map((e) => e.msg).join(" ")
      : detail;
    throw new ApiError(
      typeof reason === "string" ? reason : "Unable to load this information.",
      response.status,
    );
  }
  return data as T;
}
