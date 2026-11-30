export async function apiRequest<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch("/api/backend/" + path.replace(/^\/+/, ""), {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
    cache: "no-store"
  });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = typeof payload?.detail === "string" ? payload.detail :
      typeof payload?.error === "string" ? payload.error : "ORION API returned HTTP " + response.status;
    throw new Error(detail);
  }
  return payload as T;
}
