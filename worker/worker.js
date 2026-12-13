// myguest 관리자용 Cloudflare Worker (workers.dev). 화면은 https://coconehouse.com 에서 호출
// KV binding: MYGUEST
// Secrets: ADMIN_PASSWORD (관리자 비밀번호), API_TOKEN (예약 작업용 읽기/기록 토큰), SESSION_SECRET (세션 서명용)

const SESSION_HOURS = 12;
const MAX_FAILS = 5;
const LOCK_SECONDS = 15 * 60;
const TYPES = ["mansion", "rent", "house", "apartment"];
const ORIGINS = ["https://coconehouse.com", "https://www.coconehouse.com"];
let CORS = {};

export default {
  async fetch(req, env) {
    const origin = req.headers.get("origin") || "";
    CORS = ORIGINS.includes(origin)
      ? { "access-control-allow-origin": origin, "access-control-allow-headers": "content-type, authorization",
          "access-control-allow-methods": "GET, POST, PUT, OPTIONS", "vary": "origin" }
      : {};
    if (req.method === "OPTIONS") return new Response(null, { status: 204, headers: CORS });
    const url = new URL(req.url);
    const path = url.pathname.replace(/\/+$/, "");
    try {
      if (path === "/api/login" && req.method === "POST") return login(req, env);
      if (path === "/api/session" && req.method === "GET")
        return json({ admin: await isAdmin(req, env) });

      if (path === "/api/recipients") {
        const admin = await isAdmin(req, env);
        const bot = isBot(req, env);
        if (req.method === "GET") {
          if (!admin && !bot) return json({ error: "unauthorized" }, 401);
          return json({ recipients: await getList(env, "recipients") });
        }
        if (req.method === "PUT") {
          if (!admin) return json({ error: "unauthorized" }, 401);
          const body = await req.json();
          const list = sanitize(body.recipients);
          await env.MYGUEST.put("recipients", JSON.stringify(list));
          return json({ ok: true, recipients: list });
        }
      }

      if (path === "/api/sendlog") {
        if (req.method === "GET") {
          if (!(await isAdmin(req, env)) && !isBot(req, env)) return json({ error: "unauthorized" }, 401);
          return json({ log: await getList(env, "sendlog") });
        }
        if (req.method === "POST") {
          if (!isBot(req, env)) return json({ error: "unauthorized" }, 401);
          const entry = await req.json();
          const log = await getList(env, "sendlog");
          log.unshift({ ...entry, at: new Date().toISOString() });
          await env.MYGUEST.put("sendlog", JSON.stringify(log.slice(0, 365)));
          return json({ ok: true });
        }
      }
      return json({ error: "not found" }, 404);
    } catch (e) {
      return json({ error: "server error" }, 500);
    }
  },
};

function json(obj, status = 200, headers = {}) {
  return new Response(JSON.stringify(obj), {
    status,
    headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store", ...CORS, ...headers },
  });
}

async function getList(env, key) {
  const v = await env.MYGUEST.get(key);
  return v ? JSON.parse(v) : [];
}

function sanitize(list) {
  if (!Array.isArray(list)) throw new Error("bad list");
  return list.slice(0, 200).map((r) => ({
    id: String(r.id || crypto.randomUUID()).slice(0, 40),
    name: String(r.name || "").slice(0, 60),
    email: String(r.email || "").trim().slice(0, 120),
    relation: String(r.relation || "").slice(0, 60),
    active: !!r.active,
    types: (Array.isArray(r.types) ? r.types : TYPES).filter((t) => TYPES.includes(t)),
    memo: String(r.memo || "").slice(0, 300),
  })).filter((r) => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(r.email));
}

function safeEqual(a, b) {
  const x = new TextEncoder().encode(String(a));
  const y = new TextEncoder().encode(String(b));
  let diff = x.length ^ y.length;
  for (let i = 0; i < Math.max(x.length, y.length); i++) diff |= (x[i] || 0) ^ (y[i] || 0);
  return diff === 0;
}

function bearer(req) {
  const h = req.headers.get("authorization") || "";
  return h.startsWith("Bearer ") ? h.slice(7) : "";
}

function isBot(req, env) {
  return !!env.API_TOKEN && safeEqual(bearer(req), env.API_TOKEN);
}

async function hmac(secret, msg) {
  const key = await crypto.subtle.importKey("raw", new TextEncoder().encode(secret),
    { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const sig = await crypto.subtle.sign("HMAC", key, new TextEncoder().encode(msg));
  return btoa(String.fromCharCode(...new Uint8Array(sig))).replace(/[+/=]/g, (c) => ({ "+": "-", "/": "_", "=": "" }[c]));
}

async function isAdmin(req, env) {
  const t = bearer(req);
  if (!t.startsWith("s.")) return false;
  const [, exp, sig] = t.split(".");
  if (!exp || !sig || Date.now() > Number(exp)) return false;
  return safeEqual(sig, await hmac(env.SESSION_SECRET, "admin." + exp));
}

async function login(req, env) {
  const ip = req.headers.get("cf-connecting-ip") || "unknown";
  const failKey = "fail:" + ip;
  const fails = Number((await env.MYGUEST.get(failKey)) || 0);
  if (fails >= MAX_FAILS) return json({ error: "locked", message: "잠시 후 다시 시도하세요 (15분)." }, 429);

  const { password } = await req.json().catch(() => ({}));
  if (!env.ADMIN_PASSWORD || !safeEqual(password || "", env.ADMIN_PASSWORD)) {
    await env.MYGUEST.put(failKey, String(fails + 1), { expirationTtl: LOCK_SECONDS });
    return json({ error: "wrong", remaining: MAX_FAILS - fails - 1 }, 401);
  }
  await env.MYGUEST.delete(failKey);
  const exp = Date.now() + SESSION_HOURS * 3600 * 1000;
  const session = "s." + exp + "." + (await hmac(env.SESSION_SECRET, "admin." + exp));
  return json({ ok: true, session, expires: exp });
}
