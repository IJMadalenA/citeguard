export class ProxyError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

async function parseError(response: Response): Promise<string> {
  try {
    const payload = (await response.json()) as { detail?: string; message?: string };
    return payload.detail ?? payload.message ?? `Error ${response.status}`;
  } catch {
    return `Error ${response.status}`;
  }
}

export async function proxyGet<T>(path: string): Promise<T> {
  const response = await fetch(`/api/proxy${path}`, { cache: "no-store" });
  if (!response.ok) throw new ProxyError(response.status, await parseError(response));
  return (await response.json()) as T;
}

export async function proxyPost<T>(path: string, body: unknown): Promise<T> {
  const response = await fetch(`/api/proxy${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!response.ok) throw new ProxyError(response.status, await parseError(response));
  return (await response.json()) as T;
}
