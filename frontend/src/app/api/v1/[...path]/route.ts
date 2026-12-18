import { NextRequest, NextResponse } from "next/server";
import { backendUrl } from "@/lib/backend";

async function proxy(request: NextRequest) {
  const origin = request.headers.get("origin");
  const writes = request.method !== "GET" && request.method !== "HEAD";
  if (writes && origin && origin !== `http://${request.headers.get("host")}` && origin !== `https://${request.headers.get("host")}`) {
    return NextResponse.json({ detail: "Cross-site request rejected." }, { status: 403 });
  }

  const endpoint = backendUrl(request.nextUrl.pathname);
  endpoint.search = request.nextUrl.search;
  const headers = new Headers({ "X-PS7-Browser": "1" });
  for (const name of ["content-type", "authorization", "cookie"]) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }

  try {
    const response = await fetch(endpoint, {
      method: request.method,
      headers,
      body: writes ? await request.arrayBuffer() : undefined,
      signal: AbortSignal.timeout(90_000),
      redirect: "manual",
      cache: "no-store",
    });
    const responseHeaders = new Headers();
    for (const name of ["content-type", "www-authenticate", "set-cookie", "cache-control"]) {
      const value = response.headers.get(name);
      if (value) responseHeaders.set(name, value);
    }
    return new Response(response.body, { status: response.status, headers: responseHeaders });
  } catch {
    return NextResponse.json(
      { detail: "The local answering service is unavailable. Check that the backend is running." },
      { status: 503 },
    );
  }
}

export { proxy as GET, proxy as HEAD, proxy as POST, proxy as DELETE };
