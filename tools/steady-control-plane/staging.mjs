// SPDX-License-Identifier: LGPL-2.1-or-later
// Single-tenant staging. There are no installer, command, plan or signing routes.
import { createRemoteJWKSet, jwtVerify, base64url } from "jose";
import { dashboard } from "./dashboard.mjs";

const operator = "https://scp-staging.yubi-os.com";
const device = "https://scp-devices-staging.yubi-os.com";
const tenant = "yubios-staging";
const encoder = new TextEncoder();
const hex = bytes => Array.from(new Uint8Array(bytes), n => n.toString(16).padStart(2, "0")).join("");
const hash = async input => hex(await crypto.subtle.digest("SHA-256", typeof input === "string" ? encoder.encode(input) : input));
const random = () => base64url.encode(crypto.getRandomValues(new Uint8Array(32)));
const headers = {
  "Cache-Control": "private, no-store",
  "X-Content-Type-Options": "nosniff",
  "X-Frame-Options": "DENY",
  "Referrer-Policy": "no-referrer",
  "Strict-Transport-Security": "max-age=86400",
  "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
};
const json = (obj, status = 200) => Response.json(obj, { status, headers });
const matches = (s, re) => typeof s === "string" && re.test(s);
const hex32 = /^[0-9a-f]{32}$/;
const hex64 = /^[0-9a-f]{64}$/;
const token = /^[A-Za-z0-9_-]{43}$/;

class Denied extends Error {
  constructor(status, reason) { super(reason); this.status = status; }
}
function requireThat(ok, status = 400, reason = "Invalid request") {
  if (!ok) throw new Denied(status, reason);
}
function fields(obj, keys) {
  requireThat(obj && typeof obj === "object" && !Array.isArray(obj) &&
    Object.keys(obj).length === keys.length && keys.every(k => Object.hasOwn(obj, k)));
}
function parse(bytes) {
  try { return JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(bytes)); }
  catch { throw new Denied(400, "Invalid JSON"); }
}
async function body(req) {
  requireThat(req.method === "POST", 405, "POST required");
  requireThat(req.headers.get("Content-Type")?.split(";")[0].trim().toLowerCase() === "application/json",
    415, "JSON required");
  requireThat(req.body);
  const buf = new Uint8Array(4096);
  let len = 0;
  for await (const chunk of req.body) {
    requireThat(len + chunk.length <= buf.length, 413, "Request too large");
    buf.set(chunk, len);
    len += chunk.length;
  }
  return parse(buf.subarray(0, len));
}

const keysets = new Map();
async function authorize(req, env) {
  const jwt = req.headers.get("Cf-Access-Jwt-Assertion");
  requireThat(jwt && jwt.length <= 12288 && matches(env.TEAM, /^[a-z0-9-]+\.cloudflareaccess\.com$/) &&
    matches(env.AUD, hex64) && matches(env.OPERATOR_HASH, hex64), 403, "Access denied");
  const issuer = "https://" + env.TEAM;
  if (!keysets.has(issuer))
    keysets.set(issuer, createRemoteJWKSet(new URL(issuer + "/cdn-cgi/access/certs")));
  let claims;
  try {
    ({ payload: claims } = await jwtVerify(jwt, keysets.get(issuer), {
      algorithms: ["RS256"], issuer, audience: env.AUD, requiredClaims: ["exp", "iat", "sub", "email"],
    }));
  } catch { throw new Denied(403, "Access denied"); }
  requireThat(typeof claims.email === "string" && claims.sub && claims.iat <= Date.now() / 1000 + 30 &&
    await hash(claims.email.toLowerCase()) === env.OPERATOR_HASH, 403, "Access denied");
}

function certificate(req) {
  // Read Cloudflare's connection metadata only. Never accept forwarded client headers.
  const auth = req.cf?.tlsClientAuth;
  const cert = auth?.certFingerprintSHA256?.replaceAll(":", "").toLowerCase();
  requireThat(req.cf?.tlsVersion === "TLSv1.3" && auth?.certPresented === "1" &&
    auth.certVerified === "SUCCESS" && auth.certRevoked === "0" && matches(cert, hex64),
    403, "Valid client certificate required");
  return cert;
}

async function limited(env, key) {
  const result = await env.LIMIT.limit({ key });
  requireThat(result.success, 429, "Retry later");
}

async function consoleRoute(req, url, env, now) {
  await authorize(req, env);
  await limited(env, "operator");
  const db = env.DB;
  const path = url.pathname;
  if (req.method === "GET" && path === "/" && !url.search) {
    const nonce = random();
    return new Response(dashboard(nonce), { headers: {
      ...headers, "Content-Type": "text/html; charset=utf-8",
      "Content-Security-Policy": `default-src 'none'; style-src 'nonce-${nonce}'; script-src 'nonce-${nonce}'; connect-src 'self'; img-src 'self' data:; form-action 'none'; base-uri 'none'; frame-ancestors 'none'`,
    } });
  }
  if (req.method === "GET" && path === "/v1/fleet") {
    const cursor = url.searchParams.get("cursor") ?? "";
    requireThat(!url.search || (matches(cursor, hex32) && url.search === "?cursor=" + cursor));
    const { results } = await db.prepare(`SELECT id,status,fingerprint,created_at AS createdAt,
        last_seen AS lastSeen,inventory FROM devices
        WHERE tenant=? AND id>? ORDER BY id LIMIT 101`).bind(tenant, cursor).all();
    const devices = results.slice(0, 100).map(d => ({...d, inventory: d.inventory && JSON.parse(d.inventory)}));
    return json({ now, devices, nextCursor: results.length > 100 ? devices.at(-1).id : null });
  }

  const change = /^\/v1\/devices\/([0-9a-f]{32})\/(approve|revoke)$/.exec(path);
  requireThat(!url.search && (change || path === "/v1/pairings"), 404, "Not found");
  requireThat(req.headers.get("Origin") === operator && req.headers.get("X-SCP-Request") === "1",
    403, "Same-origin operator required");
  const input = await body(req);
  if (!change) {
    fields(input, []);
    const code = random(), expiresAt = now + 600;
    const [, created] = await db.batch([
      db.prepare("DELETE FROM pairings WHERE tenant=? AND expires_at<=?").bind(tenant, now),
      db.prepare(`INSERT INTO pairings SELECT ?,?,?
        WHERE (SELECT count(*) FROM pairings WHERE tenant=?) < 20`)
        .bind(tenant, await hash(code), expiresAt, tenant),
    ]);
    requireThat(created.meta.changes === 1, 429, "Too many recent invitations");
    return json({code, expiresAt, deviceOrigin: device}, 201);
  }
  fields(input, ["fingerprint"]);
  requireThat(matches(input.fingerprint, hex64));
  const approve = change[2] === "approve";
  const updated = await db.prepare(approve ?
    `UPDATE devices SET status='active',changed_at=? WHERE tenant=? AND id=? AND fingerprint=?
       AND status='pending' AND created_at>? RETURNING id` :
    `UPDATE devices SET status='revoked',changed_at=?,nonce_hash=NULL,nonce_expires=NULL,
       inventory=NULL WHERE tenant=? AND id=? AND fingerprint=? AND status!='revoked' RETURNING id`)
    .bind(now, tenant, change[1], input.fingerprint, ...(approve ? [now - 86400] : [])).first();
  requireThat(updated, 409, "Device expired, changed or unavailable");
  return json({status: approve ? "active" : "revoked"});
}

function decode(value) {
  requireThat(matches(value, /^[A-Za-z0-9_-]+$/) && value.length % 4 !== 1);
  const out = base64url.decode(value);
  requireThat(base64url.encode(out) === value);
  return out;
}
async function verify(envelope, rawKey) {
  let ok = false;
  try {
    const key = await crypto.subtle.importKey("raw", rawKey, "Ed25519", false, ["verify"]);
    ok = await crypto.subtle.verify("Ed25519", key, decode(envelope.signature), encoder.encode(envelope.payload));
  } catch { /* invalid keys and malformed signatures are denied */ }
  requireThat(ok, 403, "Invalid device signature");
}
function validateInventory(i) {
  fields(i, ["arch", "osVersion", "kernel", "bootId", "oci", "secureBoot", "usrReadOnly"]);
  requireThat(["arm64", "amd64"].includes(i.arch) && matches(i.osVersion, /^[A-Za-z0-9._+-]{1,80}$/) &&
    matches(i.kernel, /^[A-Za-z0-9._+-]{1,120}$/) &&
    matches(i.bootId, /^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/) &&
    (i.oci === null || matches(i.oci, /^sha256:[0-9a-f]{64}$/)) &&
    [i.secureBoot, i.usrReadOnly].every(v => v === null || typeof v === "boolean"));
}

async function deviceRoute(req, url, env, now) {
  const cert = certificate(req);
  await limited(env, "device:" + cert);
  const db = env.DB;
  const path = url.pathname;
  requireThat(!url.search && ["/v1/enroll", "/v1/me/challenges", "/v1/me/reports"].includes(path),
    404, "Not found");
  const input = await body(req);
  if (path === "/v1/me/challenges") {
    fields(input, ["id"]);
    requireThat(matches(input.id, hex32));
    const nonce = random(), expiresAt = now + 120;
    // Only the most recently issued challenge can be consumed.
    const result = await db.prepare(`UPDATE devices SET nonce_hash=?,nonce_expires=?
        WHERE tenant=? AND id=? AND cert=? AND status='active'`)
      .bind(await hash(nonce), expiresAt, tenant, input.id, cert).run();
    requireThat(result.meta.changes === 1, 403, "Active enrollment required");
    return json({nonce, expiresAt});
  }

  fields(input, ["payload", "signature"]);
  requireThat(matches(input.signature, /^[A-Za-z0-9_-]{86}$/));
  const p = parse(decode(input.payload));
  requireThat(p?.v === 1 && p.origin === device);
  if (path === "/v1/enroll") {
    fields(p, ["v", "origin", "kind", "code", "publicKey"]);
    requireThat(p.kind === "enroll" && matches(p.code, token) && matches(p.publicKey, token));
    const key = decode(p.publicKey);
    await verify(input, key);
    const fingerprint = await hash(key), pairing = await hash(p.code);
    const id = hex(crypto.getRandomValues(new Uint8Array(16)));
    // Unique invitation, certificate and signing-key identities arbitrate concurrent requests.
    // A network retry can recover only its own still-pending record.
    const [, found] = await db.batch([
      db.prepare(`INSERT OR IGNORE INTO devices(tenant,id,pairing,cert,fingerprint,public_key,created_at,changed_at)
        SELECT tenant,?,code_hash,?,?,?,?,? FROM pairings
        WHERE tenant=? AND code_hash=? AND expires_at>? AND
          (SELECT count(*) FROM devices WHERE tenant=?) < 500`)
        .bind(id, cert, fingerprint, p.publicKey, now, now, tenant, pairing, now, tenant),
      db.prepare(`SELECT d.id,d.status,d.fingerprint FROM devices d
        JOIN pairings p ON p.tenant=d.tenant AND p.code_hash=d.pairing
        WHERE d.tenant=? AND d.pairing=? AND d.cert=? AND d.fingerprint=?
        AND d.status='pending' AND p.expires_at>?`).bind(tenant, pairing, cert, fingerprint, now),
    ]);
    requireThat(found.results.length === 1, 403, "Pairing unavailable");
    return json(found.results[0]);
  }

  fields(p, ["v", "origin", "kind", "id", "nonce", "inventory"]);
  requireThat(p.kind === "inventory" && matches(p.id, hex32) && matches(p.nonce, token));
  validateInventory(p.inventory);
  const row = await db.prepare(`SELECT public_key FROM devices
    WHERE tenant=? AND id=? AND cert=? AND status='active'`).bind(tenant, p.id, cert).first();
  requireThat(row, 403, "Active enrollment required");
  await verify(input, decode(row.public_key));
  // The final conditional write consumes the nonce and rechecks revocation in one operation.
  const result = await db.prepare(`UPDATE devices SET nonce_hash=NULL,nonce_expires=NULL,
    last_seen=?,inventory=? WHERE tenant=? AND id=? AND cert=? AND status='active'
    AND nonce_hash=? AND nonce_expires>? RETURNING id`)
    .bind(now, JSON.stringify(p.inventory), tenant, p.id, cert, await hash(p.nonce), now).first();
  requireThat(result, 409, "Expired or superseded report");
  return json({accepted:true});
}

export default {
  async fetch(req, env) {
    try {
      const url = new URL(req.url);
      const now = Math.floor(Date.now() / 1000);
      if (url.origin === operator) return await consoleRoute(req, url, env, now);
      if (url.origin === device) return await deviceRoute(req, url, env, now);
      return json({error:"Not found"}, 404);
    } catch (e) {
      if (e instanceof Denied) return json({error:e.message}, e.status);
      return json({error:"Service unavailable"}, 503);
    }
  },
};
