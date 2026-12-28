import type { Session } from "./types";

const BASE = import.meta.env.VITE_API_URL ?? "/api";
const STORAGE_KEY = "claimassist.session";

export class ApiError extends Error {
  status: number;
  missingFields: string[];
  constructor(status: number, message: string, missingFields: string[] = []) {
    super(message);
    this.status = status;
    this.missingFields = missingFields;
  }
}

export function loadSession(): Session | null {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    return raw ? (JSON.parse(raw) as Session) : null;
  } catch {
    return null;
  }
}

export function saveSession(session: Session | null) {
  try {
    if (session) window.localStorage.setItem(STORAGE_KEY, JSON.stringify(session));
    else window.localStorage.removeItem(STORAGE_KEY);
  } catch {
    /* storage can be unavailable; the session then lasts until the page reloads */
  }
}

let onUnauthorized: () => void = () => {};
export function setUnauthorizedHandler(handler: () => void) {
  onUnauthorized = handler;
}

/** Turn FastAPI's different error shapes into one readable sentence. */
function readError(status: number, body: unknown): ApiError {
  const detail = (body as { detail?: unknown })?.detail;
  if (typeof detail === "string") return new ApiError(status, detail);
  if (Array.isArray(detail)) {
    const parts = detail.map((d) => {
      const item = d as { msg?: string; message?: string; loc?: unknown[]; field?: unknown };
      const where = item.field ?? item.loc?.filter((x) => x !== "body").join(".");
      const text = (item.message ?? item.msg ?? "Invalid value").replace(/^Value error, /, "");
      return where ? `${String(where).replace(/_/g, " ")}: ${text}` : text;
    });
    return new ApiError(status, parts.join(". "));
  }
  if (detail && typeof detail === "object") {
    const d = detail as { message?: string; missing_fields?: string[] };
    return new ApiError(status, d.message ?? "Something went wrong", d.missing_fields ?? []);
  }
  return new ApiError(status, status >= 500 ? "The server had a problem. Try again in a moment." : "Request failed");
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const session = loadSession();
  const headers = new Headers(init.headers);
  if (session) headers.set("Authorization", `Bearer ${session.token}`);
  if (init.body && !(init.body instanceof FormData) && !(init.body instanceof URLSearchParams)) {
    headers.set("Content-Type", "application/json");
  }
  let response: Response;
  try {
    response = await fetch(`${BASE}${path}`, { ...init, headers });
  } catch {
    throw new ApiError(0, "Can't reach the ClaimAssist server. Check that the backend is running.");
  }
  if (response.status === 401 && session) onUnauthorized();
  const text = await response.text();
  const body = text ? JSON.parse(text) : null;
  if (!response.ok) throw readError(response.status, body);
  return body as T;
}

export const api = {
  get: <T>(path: string) => request<T>(path),
  post: <T>(path: string, data?: unknown) =>
    request<T>(path, { method: "POST", body: data === undefined ? undefined : JSON.stringify(data) }),
  put: <T>(path: string, data: unknown) => request<T>(path, { method: "PUT", body: JSON.stringify(data) }),
  delete: <T>(path: string) => request<T>(path, { method: "DELETE" }),
  upload: <T>(path: string, form: FormData) => request<T>(path, { method: "POST", body: form }),
  form: <T>(path: string, form: URLSearchParams) => request<T>(path, { method: "POST", body: form }),

  /** Photos need the sign-in header, so they are fetched as blobs instead of plain <img src>. */
  async blobUrl(path: string): Promise<string> {
    const session = loadSession();
    const response = await fetch(`${BASE}${path}`, {
      headers: session ? { Authorization: `Bearer ${session.token}` } : {},
    });
    if (!response.ok) throw new ApiError(response.status, "Photo could not be loaded");
    return URL.createObjectURL(await response.blob());
  },
};
