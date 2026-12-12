const API_URL = (process.env.CITEGUARD_API_URL ?? "http://127.0.0.1:8001").replace(
  /\/$/,
  "",
);
const API_KEY = process.env.CITEGUARD_API_KEY ?? "";

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

export async function apiGet<T>(path: string): Promise<T> {
  const response = await fetch(`${API_URL}/api/v1${path}`, {
    headers: { "X-API-Key": API_KEY },
    cache: "no-store",
  });
  if (!response.ok) {
    throw new ApiError(response.status, `API request failed: ${response.status}`);
  }
  return (await response.json()) as T;
}

export async function apiGetOrNull<T>(path: string): Promise<T | null> {
  const response = await fetch(`${API_URL}/api/v1${path}`, {
    headers: { "X-API-Key": API_KEY },
    cache: "no-store",
  });
  if (response.status === 404) return null;
  if (!response.ok) {
    throw new ApiError(response.status, `API request failed: ${response.status}`);
  }
  return (await response.json()) as T;
}
