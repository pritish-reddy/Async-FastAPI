import type { NextRequest } from "next/server";
export function GET(request: NextRequest) {
  return Response.json(
    { present: request.cookies.has("refresh_session") },
    { headers: { "Cache-Control": "private, no-store" } },
  );
}
