// Backend client: Supabase Auth session token for signed-in users, per-design guest token for guests.
// The Supabase library loads only when a session exists or the user signs in, so guests never fetch it.
const BASE = `${(window.APP_CONFIG && window.APP_CONFIG.apiUrl) || ""}/api/v1`;

export class ApiError extends Error {
  constructor(status, body) {
    super(body.message || "שגיאה בתקשורת עם השרת");
    this.status = status;
    this.body = body;
  }
}

// Pinned build with a Subresource Integrity hash: the browser refuses the file if the CDN serves anything else.
const SUPABASE_JS = "https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2.120.0/dist/umd/supabase.js";
const SUPABASE_SRI = "sha384-52qrr4g2otI6DO3GY9aVkrMvpcIQmZsUFXzMF3SqV/x7cWDxfdXmNBaNj1lio1MV";
let client;

function loadScript() {
  if (window.supabase?.createClient) return Promise.resolve();
  return new Promise((resolve, reject) => {
    const s = document.createElement("script");
    Object.assign(s, { src: SUPABASE_JS, integrity: SUPABASE_SRI, crossOrigin: "anonymous", onload: resolve,
      onerror: () => reject(new ApiError(0, { code: "network", message: "לא ניתן לטעון את רכיב ההתחברות. נסו שוב." })) });
    document.head.append(s);
  });
}

/** The Supabase client, created once from the public settings the backend serves (no secret in the browser). */
export function supa() {
  client ??= (async () => {
    const res = await fetch(`${BASE}/auth/config`).catch(() => null);
    const cfg = res && res.ok ? await res.json() : null;
    if (!cfg) throw new ApiError(503, { code: "auth_not_configured", message: "ההתחברות לא זמינה כרגע. נסו שוב מאוחר יותר." });
    await loadScript();
    return window.supabase.createClient(cfg.supabase_url, cfg.publishable_key,
      { auth: { persistSession: true, autoRefreshToken: true, detectSessionInUrl: true } });
  })();
  client.catch(() => { client = undefined; });
  return client;
}

const hasSession = () => Object.keys(localStorage).some((k) => k.startsWith("sb-") && k.endsWith("-auth-token"));
const linkInUrl = () => /(^|[#&?])(access_token|error_description|code)=/.test(location.hash + location.search);

export const auth = {
  /** The profile from our backend (name, role), cached for the header. Not a credential. */
  get user() { try { return JSON.parse(localStorage.getItem("user") || "null"); } catch { return null; } },
  setUser(user) { localStorage.setItem("user", JSON.stringify(user)); },
  clear() { localStorage.removeItem("user"); localStorage.removeItem("token"); },
  /** A fresh access token (the library refreshes it), or null for guests. */
  async token() {
    if (!hasSession()) return null;
    const { data } = await (await supa()).auth.getSession();
    return data.session?.access_token || null;
  },
  /** After Supabase signs the user in: load the profile from the backend and cache it. */
  async loadProfile() {
    const user = await api("/auth/me");
    auth.setUser(user);
    return user;
  },
  async signOut() {
    try { if (hasSession()) await (await supa()).auth.signOut(); } finally { auth.clear(); }
  },
  /** Finishes a sign-in that arrives in the URL (email confirmation link) and keeps the cached profile in step. */
  async sync() {
    if (!hasSession() && !linkInUrl()) { auth.clear(); return null; }
    const { data } = await (await supa()).auth.getSession();
    if (!data.session) { auth.clear(); return null; }
    return auth.user || auth.loadProfile();
  },
};

export const guest = {
  get: (id) => localStorage.getItem(`guest:${id}`),
  set: (id, token) => localStorage.setItem(`guest:${id}`, token),
  drop: (id) => localStorage.removeItem(`guest:${id}`),
};

export async function api(path, { method = "GET", body, configId } = {}) {
  const headers = { "Content-Type": "application/json" };
  const token = await auth.token();
  if (token) headers.Authorization = `Bearer ${token}`;
  const gt = configId && guest.get(configId);
  if (gt) headers["X-Guest-Token"] = gt;
  let res;
  try {
    res = await fetch(BASE + path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) });
  } catch {
    throw new ApiError(0, { code: "network", message: "אין חיבור לשרת. בדקו את החיבור ונסו שוב." });
  }
  const data = await res.json().catch(() => ({}));
  if (res.status === 401 && token) await auth.signOut();
  if (!res.ok) throw new ApiError(res.status, data);
  return data;
}
