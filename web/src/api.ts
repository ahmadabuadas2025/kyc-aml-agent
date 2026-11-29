// Tiny API client. The API key comes from the user picker (dev keys in configs/users.yaml).
export const USERS = [
  { name: "ana.analyst", role: "analyst", key: "dev-analyst-key" },
  { name: "omar.officer", role: "officer", key: "dev-officer-key" },
  { name: "adass", role: "admin", key: "dev-admin-key" },
  { name: "aya.auditor", role: "auditor", key: "dev-auditor-key" },
] as const;

export function getKey(): string {
  try {
    return localStorage.getItem("apiKey") ?? USERS[0].key;
  } catch {
    return USERS[0].key;
  }
}

export async function api<T = unknown>(path: string, opts: { method?: string; body?: unknown } = {}): Promise<T> {
  const res = await fetch(`/api${path}`, {
    method: opts.method ?? (opts.body ? "POST" : "GET"),
    headers: { "Content-Type": "application/json", "X-API-Key": getKey() },
    body: opts.body ? JSON.stringify(opts.body) : undefined,
  });
  const text = await res.text();
  if (!res.ok) {
    let msg = text;
    try {
      msg = JSON.parse(text).detail ?? text;
    } catch { /* plain text */ }
    throw new Error(`${res.status}: ${typeof msg === "string" ? msg : JSON.stringify(msg)}`);
  }
  try {
    return JSON.parse(text) as T;
  } catch {
    return text as T;
  }
}

export type Ev = { node: string; component: string; detail: string; prompt_version: string | null; ms: number };
