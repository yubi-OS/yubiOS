// SPDX-License-Identifier: LGPL-2.1-or-later
import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { createHash, generateKeyPairSync, sign } from "node:crypto";
import { readFileSync } from "node:fs";
import { Miniflare, Response, convertV4MiniflareOptions } from "miniflare";
import { SignJWT } from "jose";

const admin = "https://scp-staging.yubi-os.com";
const agent = "https://scp-devices-staging.yubi-os.com";
const team = "unit.cloudflareaccess.com", email = "operator@example.invalid", aud = "1".repeat(64);
const hash = s => createHash("sha256").update(s).digest("hex");
const access = generateKeyPairSync("rsa", { modulusLength: 2048 });
const jwk = { ...access.publicKey.export({format:"jwk"}), kid: "test", alg: "RS256" };
const cert = { certPresented: "1", certVerified: "SUCCESS", certRevoked: "0",
  certFingerprintSHA256: "a".repeat(64) };
const inventory = { arch:"arm64", osVersion:"45", kernel:"6.18.0",
  bootId:"a0cb78dc-87bd-43c4-b064-9551db3f1d53", oci:null, secureBoot:null, usrReadOnly:true };
let mf, db, jwt;
function assertion(extra = {}, key = access.privateKey) {
  return new SignJWT({ sub:"operator", email, iss:"https://" + team, aud,
    exp:Math.floor(Date.now()/1000) + 120, ...extra })
    .setIssuedAt().setProtectedHeader({alg:"RS256",kid:"test"}).sign(key);
}
before(async () => {
  jwt = await assertion();
  mf = new Miniflare(convertV4MiniflareOptions({
    host:"127.0.0.1", cf:false, workers:[{ name:"test", modules:true, compatibilityDate:"2026-12-31",
    scriptPath:".cloudflare/output/v1/workers/default/bundle/index.js",
    bindings:{TEAM:team, AUD:aud, OPERATOR_HASH:hash(email)}, d1Databases:["DB"],
    ratelimits:{LIMIT:{namespace_id:"367101", simple:{limit:60,period:60}}},
    outboundService: req => {
      assert.equal(req.url, "https://" + team + "/cdn-cgi/access/certs");
      return Response.json({keys:[jwk]});
    },
  }]}));
  db = await mf.getD1Database("DB");
  const sql = readFileSync("schema.sql","utf8").replace(/^--.*$/gm,"").trim();
  await db.batch(sql.split(/\n(?=CREATE )/).map(s => db.prepare(s.trim())));
});
after(async () => { await mf?.dispose(); });

function op(path, content, token = jwt, origin = admin) {
  return mf.dispatchFetch(admin + path, {
    method:content ? "POST" : "GET",
    headers:{"Cf-Access-Jwt-Assertion":token, Origin:origin, "Content-Type":"application/json", "X-SCP-Request":"1"},
    body:content ? JSON.stringify(content) : undefined,
  });
}
function device(path, content, tls = cert) {
  return mf.dispatchFetch(agent + "/v1/" + path, {
    method:"POST", headers:{"Content-Type":"application/json", "X-Client-Cert":cert.certFingerprintSHA256},
    cf:{tlsVersion:"TLSv1.3",tlsClientAuth:tls}, body:JSON.stringify(content),
  });
}
const pair = () => generateKeyPairSync("ed25519");
const raw = keys => keys.publicKey.export({format:"jwk"}).x;
function signed(keys, data) {
  const payload = Buffer.from(JSON.stringify({v:1,origin:agent,...data})).toString("base64url");
  return {payload, signature:sign(null, Buffer.from(payload), keys.privateKey).toString("base64url")};
}
async function result(res, status = 200) {
  const r = await res, obj = await r.json();
  assert.equal(r.status, status, JSON.stringify(obj));
  return obj;
}

test("untrusted host, device, assertion, role or cross-site write cannot access inventory", async () => {
  assert.equal((await mf.dispatchFetch("https://other.invalid/v1/fleet")).status, 404);
  for (const token of ["","junk",await assertion({iss:"https://wrong.invalid"}),
    await assertion({email:"someone@example.invalid"}), await assertion({exp:1}),
    await assertion({aud:"other"}), await assertion({},generateKeyPairSync("rsa",{modulusLength:2048}).privateKey)]) {
    await result(op("/v1/fleet",null,token),403);
  }
  await result(op("/v1/pairings",{},jwt,"https://wrong.invalid"),403);
  await result(op("/v1/apply",{}),404);
  await result(op("/v1/preview",{}),404);
  await result(op("/v1/fleet?tenant=other"),400);
  for (const tls of [{},{...cert,certVerified:"FAILED"},{...cert,certRevoked:"1"}])
    await result(device("me/challenges",{},tls),403);
  await result(device("me/reports",{pad:"x".repeat(4096)}),413);
  await result(device("me/commands",{}),404);
});

test("dashboard uses a fresh nonce for both script and style and disables caching", async () => {
  const r = await op("/");
  assert.equal(r.status,200);
  assert.match(r.headers.get("cache-control"), /no-store/);
  const nonce = r.headers.get("content-security-policy").match(/script-src 'nonce-([^']+)'/)[1];
  const page = await r.text();
  assert.ok(page.includes('<script nonce="' + nonce + '">') && page.includes('<style nonce="' + nonce + '">'));
  assert.ok(!(await (await op("/")).text()).includes(nonce));
});

test("one invitation, one owner-approved key, fresh inventory, revocation and tenant isolation", async () => {
  const keys = pair(), wrong = pair();
  const {code} = await result(op("/v1/pairings",{}),201);
  const enroll = k => signed(k, {kind:"enroll", publicKey:raw(k), code});
  const a = await result(device("enroll",enroll(keys)));
  assert.equal(a.status,"pending");
  assert.equal(a.fingerprint,hash(Buffer.from(raw(keys),"base64url")));
  assert.deepEqual(await result(device("enroll",enroll(keys))),a);
  const otherCert = {...cert,certFingerprintSHA256:"b".repeat(64)};
  await result(device("enroll",enroll(wrong),otherCert),403);
  const {id,fingerprint} = a;
  const change = action => op("/v1/devices/" + id + "/" + action,{fingerprint});
  const challenge = tls => device("me/challenges",{id},tls);
  await result(challenge(),403);
  await result(op("/v1/devices/" + id + "/approve",{fingerprint:"f".repeat(64)}),409);
  await result(change("approve"));
  await result(change("approve"),409);
  await result(challenge(otherCert),403);
  const {nonce} = await result(challenge());
  const report = (n, k = keys, i = inventory) => device("me/reports",signed(k,{kind:"inventory",id,nonce:n,inventory:i}));
  await result(report(nonce,wrong),403);
  await result(report(nonce,keys,{...inventory,serial:"never"}),400);
  const responses = await Promise.all([report(nonce), report(nonce)]);
  assert.deepEqual(responses.map(r=>r.status).sort(),[200,409]);
  const stale = await result(challenge());
  await db.prepare("UPDATE devices SET nonce_expires=1 WHERE id=?").bind(id).run();
  await result(report(stale.nonce),409);
  await db.prepare(`INSERT INTO devices(tenant,id,cert,public_key,fingerprint,pairing,created_at,changed_at)
    SELECT 'other',id,cert,public_key,fingerprint,pairing,created_at,changed_at FROM devices WHERE id=?`).bind(id).run();
  const fleet = await result(op("/v1/fleet"));
  assert.equal(fleet.devices.length,1);
  assert.deepEqual(fleet.devices[0].inventory,inventory);
  const open = await result(challenge());
  await result(change("revoke"));
  await result(challenge(),403);
  await result(report(open.nonce),403);
  assert.equal((await result(op("/v1/fleet"))).devices[0].inventory,null);
  assert.equal(await db.prepare("SELECT status FROM devices WHERE tenant='other'").first("status"),"pending");
  assert.equal(await db.prepare("SELECT count(*) AS n FROM events WHERE tenant!='other'").first("n"),4);
});

test("expiry, pairing race and invitation quota", async () => {
  const invite = () => result(op("/v1/pairings",{}),201);
  const register = (code, letter) => {
    const k = pair();
    return device("enroll",signed(k,{kind:"enroll",publicKey:raw(k),code}),
      {...cert,certFingerprintSHA256:letter.repeat(64)});
  };
  const old = await invite();
  await db.prepare("UPDATE pairings SET expires_at=1").run();
  await result(register(old.code,"c"),403);
  const {code} = await invite();
  const responses = await Promise.all(["c","d"].map(l=>register(code,l)));
  assert.deepEqual(responses.map(r=>r.status).sort(),[200,403]);
  for (let i=1;i<20;i++) await invite();
  await result(op("/v1/pairings",{}),429);
});
