import { revalidateTag } from "next/cache";
import { NextRequest } from "next/server";
import { backend } from "@/lib/backend";
import { CATALOG_TAG } from "@/lib/catalog";

const routes: Record<string, RegExp> = {
  GET: /^\/(auth\/me|orders(\/\d+)?|products(\/\d+)?|inventory(\/\d+)?|admin\/analytics\/sales|health\/db)$/,
  POST: /^\/(auth\/(register|login|refresh|logout)|orders\/\d+|products|inventory)$/,
  PATCH: /^\/products\/\d+$/,
  DELETE: /^\/products\/\d+$/,
};
const failure = (detail: string, status: number) =>
  Response.json(
    { detail },
    { status, headers: { "Cache-Control": "no-store" } },
  );

async function proxy(req: NextRequest) {
  const path = req.nextUrl.pathname.slice(4);
  if (!routes[req.method]?.test(path))
    return failure("Unknown API operation.", 404);
  const headers = new Headers({ Accept: "application/json" });
  const upstream = backend();
  if (req.method !== "GET") {
    // Verify the browser's origin before translating it to the internal API's origin.
    const expected = process.env.STORE_ORIGIN
      ? new URL(process.env.STORE_ORIGIN).origin
      : req.nextUrl.protocol + "//" + req.headers.get("host");
    if (
      req.headers.get("origin") !== expected ||
      req.headers.get("x-csrf-protection") !== "1"
    )
      return failure("This request did not come from the storefront.", 403);
    headers.set("Origin", upstream);
    headers.set("X-CSRF-Protection", "1");
  }
  const auth = req.headers.get("authorization");
  if (auth) headers.set("Authorization", auth);
  const session = path === "/auth/refresh" || path === "/auth/logout";
  if (session) {
    const cookie = req.cookies.get("refresh_session")?.value;
    if (cookie && /^[a-zA-Z0-9_-]+$/.test(cookie))
      headers.set("Cookie", "refresh_session=" + cookie);
    else if (path === "/auth/refresh")
      return failure("Sign in again to restore your session.", 401);
  }
  let body: string | undefined;
  if (req.method === "PATCH" || (req.method === "POST" && !session)) {
    if (req.headers.get("content-type")?.split(";")[0] !== "application/json")
      return failure("Expected JSON.", 415);
    const reader = req.body?.getReader();
    if (!reader) return failure("Missing request body.", 400);
    const decoder = new TextDecoder();
    let size = 0;
    body = "";
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      size += value.byteLength;
      if (size > 32768) {
        await reader.cancel();
        return failure("Request too large.", 413);
      }
      body += decoder.decode(value, { stream: true });
    }
    body += decoder.decode();
    headers.set("Content-Type", "application/json");
  }
  try {
    const result = await fetch(upstream + path + req.nextUrl.search, {
      method: req.method,
      headers,
      body,
      redirect: "error",
      cache: "no-store",
      signal: AbortSignal.timeout(15000),
    });
    const outgoing = new Headers({
      "Cache-Control": "private, no-store",
      "Content-Type": "application/json",
    });
    if (session || path === "/auth/login") {
      for (const cookie of result.headers.getSetCookie()) {
        if (cookie.startsWith("refresh_session="))
          outgoing.append(
            "Set-Cookie",
            cookie.replace(/Path=\/auth(?=;|$)/i, "Path=/api/auth"),
          );
      }
    }
    if (result.status >= 500) {
      await result.body?.cancel();
      return failure("The store could not complete this request.", 502);
    }
    if (
      result.ok &&
      req.method !== "GET" &&
      /^\/(products(\/\d+)?|inventory|orders\/\d+)$/.test(path)
    ) {
      revalidateTag(CATALOG_TAG, { expire: 0 });
    }
    return new Response(result.body, {
      status: result.status,
      headers: outgoing,
    });
  } catch {
    return failure(
      "Could not reach the store. Check your connection and try again.",
      503,
    );
  }
}
export { proxy as GET, proxy as POST, proxy as PATCH, proxy as DELETE };
