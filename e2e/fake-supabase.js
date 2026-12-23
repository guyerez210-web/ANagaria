// Test-only stand-in for Supabase Auth: the backend fetches this server's public key (JWKS) exactly as it
// fetches the real project's, so the e2e tests exercise the production token check with no code switch.
// GET /e2e/token?email=... returns an access token for that email. Never run outside the e2e suite.
const crypto = require("crypto");
const http = require("http");

const PORT = Number(process.argv[2] || 8002);
const ISSUER = `http://127.0.0.1:${PORT}/auth/v1`;
const KID = "e2e-key";
// A fresh key each run: nothing signed here is valid anywhere else.
const { privateKey, publicKey } = crypto.generateKeyPairSync("ec", { namedCurve: "P-256" });
const jwk = { ...publicKey.export({ format: "jwk" }), kid: KID, alg: "ES256", use: "sig" };

const b64 = (v) => Buffer.from(typeof v === "string" ? v : JSON.stringify(v)).toString("base64url");

function token(email) {
  const now = Math.floor(Date.now() / 1000);
  const sub = crypto.createHash("sha256").update(email).digest("hex").slice(0, 32)
    .replace(/^(.{8})(.{4})(.{4})(.{4})(.{12})$/, "$1-$2-$3-$4-$5");
  const head = b64({ alg: "ES256", typ: "JWT", kid: KID });
  const body = b64({ sub, email, role: "authenticated", aud: "authenticated", iss: ISSUER, iat: now,
    exp: now + 3600, is_anonymous: false, user_metadata: { name: email.split("@")[0] } });
  const sig = crypto.sign("sha256", Buffer.from(`${head}.${body}`), { key: privateKey, dsaEncoding: "ieee-p1363" });
  return { access_token: `${head}.${body}.${sig.toString("base64url")}`, expires_at: now + 3600, user: { id: sub, email } };
}

http.createServer((req, res) => {
  const url = new URL(req.url, ISSUER);
  const send = (status, data) => { res.writeHead(status, { "Content-Type": "application/json" }); res.end(JSON.stringify(data)); };
  if (url.pathname === "/auth/v1/.well-known/jwks.json") return send(200, { keys: [jwk] });
  if (url.pathname === "/e2e/token" && url.searchParams.get("email")) return send(200, token(url.searchParams.get("email")));
  if (url.pathname === "/health") return send(200, { ok: true });
  send(404, { error: "not found" });
}).listen(PORT, "127.0.0.1");
