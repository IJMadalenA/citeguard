import { NextRequest, NextResponse } from "next/server";

const API_URL = (process.env.CITEGUARD_API_URL ?? "http://127.0.0.1:8001").replace(
  /\/$/,
  "",
);
const API_KEY = process.env.CITEGUARD_API_KEY ?? "";
const ALLOWED_ROOTS = new Set(["health", "documents", "research", "stats", "evals"]);
const RATE_LIMIT_WINDOW_MS = 60 * 60 * 1000;
const RATE_LIMITS: Record<string, { limit: number; hits: Map<string, number[]> }> = {
  research: { limit: 20, hits: new Map() },
  ingest: { limit: 10, hits: new Map() },
};

function clientIp(request: NextRequest): string {
  return (
    request.headers.get("x-forwarded-for")?.split(",")[0]?.trim() ??
    request.headers.get("x-real-ip") ??
    "local"
  );
}

function checkRateLimit(scope: "research" | "ingest", ip: string): NextResponse | null {
  const bucket = RATE_LIMITS[scope];
  const now = Date.now();
  const hits = (bucket.hits.get(ip) ?? []).filter(
    (hit) => now - hit < RATE_LIMIT_WINDOW_MS,
  );
  if (hits.length >= bucket.limit) {
    bucket.hits.set(ip, hits);
    return NextResponse.json(
      { detail: "Límite de demo alcanzado. Inténtalo más tarde." },
      { status: 429, headers: { "Retry-After": "3600" } },
    );
  }
  hits.push(now);
  bucket.hits.set(ip, hits);
  return null;
}

async function proxy(
  request: NextRequest,
  context: { params: Promise<{ path: string[] }> },
): Promise<NextResponse> {
  const { path } = await context.params;
  if (!path?.length || !ALLOWED_ROOTS.has(path[0])) {
    return NextResponse.json({ detail: "Not found" }, { status: 404 });
  }
  if (!API_KEY) {
    return NextResponse.json(
      { detail: "CITEGUARD_API_KEY is not configured" },
      { status: 503 },
    );
  }

  if (request.method === "POST") {
    const scope = path[0] === "research" ? "research" : path[1] === "ingest" ? "ingest" : null;
    if (scope) {
      const limited = checkRateLimit(scope, clientIp(request));
      if (limited) return limited;
    }
  }

  const incoming = new URL(request.url);
  const target = `${API_URL}/api/v1/${path.join("/")}${incoming.search}`;
  const body = request.method === "POST" ? await request.text() : undefined;

  try {
    const response = await fetch(target, {
      method: request.method,
      headers: { "Content-Type": "application/json", "X-API-Key": API_KEY },
      body,
      cache: "no-store",
      signal: AbortSignal.timeout(90_000),
    });
    const text = await response.text();
    return new NextResponse(text, {
      status: response.status,
      headers: {
        "Content-Type": response.headers.get("content-type") ?? "application/json",
      },
    });
  } catch {
    return NextResponse.json({ detail: "API no disponible" }, { status: 502 });
  }
}

export async function GET(
  request: NextRequest,
  context: { params: Promise<{ path: string[] }> },
) {
  return proxy(request, context);
}

export async function POST(
  request: NextRequest,
  context: { params: Promise<{ path: string[] }> },
) {
  return proxy(request, context);
}
