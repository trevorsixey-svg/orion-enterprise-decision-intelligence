import { NextRequest } from "next/server";

export const dynamic = "force-dynamic";
type RouteContext = { params: Promise<{ path: string[] }> };

async function proxy(request: NextRequest, context: RouteContext) {
  const base = process.env.ORION_API_URL;
  if (!base) {
    return Response.json(
      { error: "ORION API is not connected. Set ORION_API_URL in the frontend deployment environment." },
      { status: 503 }
    );
  }
  const { path } = await context.params;
  const suffix = path.map(encodeURIComponent).join("/");
  const incoming = new URL(request.url);
  const target = new URL(suffix + incoming.search, base.replace(/\/+$/, "") + "/");
  try {
    const upstream = await fetch(target, {
      method: request.method,
      headers: {
        "Content-Type": request.headers.get("content-type") || "application/json",
        Accept: "application/json"
      },
      body: request.method === "GET" || request.method === "HEAD" ? undefined : await request.arrayBuffer(),
      cache: "no-store",
      redirect: "manual"
    });
    return new Response(await upstream.text(), {
      status: upstream.status,
      headers: {
        "Content-Type": upstream.headers.get("content-type") || "application/json",
        "Cache-Control": "no-store"
      }
    });
  } catch {
    return Response.json(
      { error: "Unable to reach the ORION API. Check the backend URL and service health." },
      { status: 502 }
    );
  }
}
export const GET = proxy;
export const POST = proxy;
export const DELETE = proxy;
