export const API_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

function authHeaders(): Record<string, string> {
  try {
    const raw = localStorage.getItem("cbet_session");
    if (!raw) return {};
    const session = JSON.parse(raw);
    if (session?.token) return { Authorization: `Bearer ${session.token}` };
  } catch {
    // localStorage not available (SSR) — no header
  }
  return {};
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const res = await apiFetchResponse(path, options);

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (body?.detail)
        message = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch { /* no JSON body */ }
    throw new Error(message);
  }

  return res.json() as Promise<T>;
}

export async function apiFetchResponse(
  path: string,
  options: RequestInit = {}
): Promise<Response> {
  const res = await fetch(`${API_URL}${path}`, {
    ...options,
    headers: {
      ...(options.headers as Record<string, string> | undefined),
      ...authHeaders(),
    },
  });

  if (res.status === 401 && !path.includes("/auth/")) {
    try { localStorage.removeItem("cbet_session"); } catch { /* SSR */ }
    if (typeof window !== "undefined") window.location.href = "/login";
  }

  return res;
}

export function apiPost<T>(path: string, body: unknown): Promise<T> {
  return apiFetch<T>(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}
