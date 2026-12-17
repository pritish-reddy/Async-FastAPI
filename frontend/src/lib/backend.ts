// Server-side only. Never derive the upstream URL from a browser request.
export function backend() {
  const { origin, protocol } = new URL(
    process.env.API_ORIGIN || "http://127.0.0.1:8000",
  );
  if (protocol !== "http:" && protocol !== "https:")
    throw Error("Invalid API_ORIGIN");
  return origin;
}
