// SPDX-License-Identifier: LGPL-2.1-or-later
// SCP design preview. All inputs are hypothetical. No keys, writes or device calls.
const maxBytes = 64 * 1024;
const id = /^[a-z0-9][a-z0-9_-]{0,47}$/;
const digest = /^sha256:[a-f0-9]{64}$/;
const hex = /^[a-f0-9]{64}$/;
const tag = /^[a-z0-9][a-z0-9.-]{0,47}(?:=[a-z0-9][a-z0-9.-]{0,47})?$/;
const arches = ["amd64", "arm64"];

function check(valid) {
  if (!valid) throw new TypeError("Invalid preview");
}

function fields(object, keys) {
  check(object && typeof object === "object" && !Array.isArray(object));
  check(Object.keys(object).length === keys.length && keys.every(k => Object.hasOwn(object, k)));
}

function matches(pattern, value) {
  return typeof value === "string" && pattern.test(value);
}

function validateReport(r) {
  fields(r, ["id", "arch", "tags", "ageSeconds", "lockdown", "oci", "runtime"]);
  check(matches(id, r.id) && arches.includes(r.arch));
  check(Array.isArray(r.tags) && r.tags.length <= 32 && r.tags.every(t => matches(tag, t)));
  check(new Set(r.tags.map(t => t.split("=")[0])).size === r.tags.length);
  check(Number.isSafeInteger(r.ageSeconds) && r.ageSeconds >= 0);
  check(typeof r.lockdown === "boolean" && matches(digest, r.oci));
  const e = r.runtime;
  fields(e, ["evidence_version", "ima_ascii_sha256", "ima_tpm_bypass",
             "usr_ro_enforced", "usr_upper_sha256", "usr_upper_count"]);
  check(e.evidence_version === 2 && typeof e.usr_ro_enforced === "boolean");
  check([true, false, null].includes(e.ima_tpm_bypass));
  check(Number.isSafeInteger(e.usr_upper_count) && e.usr_upper_count >= 0);
  for (const hash of [e.ima_ascii_sha256, e.usr_upper_sha256]) {
    check(hash === "" || matches(hex, hash));
  }
}

function classify(plan, report) {
  if (!report) return "missing-report";
  if (report.ageSeconds > plan.maxAgeSeconds) return "stale";
  if (report.arch !== plan.arch || !report.tags.includes(plan.tag)) return "scope-mismatch";
  if (!report.lockdown) return "check-owner-enrollment";
  const e = report.runtime;
  if (!e.usr_ro_enforced || !e.usr_upper_sha256 || e.usr_upper_sha256 !== plan.upperSha256)
    return "check-usr";
  if (e.ima_tpm_bypass !== false || !e.ima_ascii_sha256) return "check-ima";
  // Even a matching OCI digest says nothing about the running UKI/composefs pair.
  return report.oci === plan.targetOci ? "check-boot-evidence" : "owner-review";
}

export function preview(input) {
  fields(input, ["plan", "reports"]);
  const { plan, reports } = input;
  fields(plan, ["members", "arch", "tag", "targetOci", "upperSha256", "maxAgeSeconds"]);
  check(arches.includes(plan.arch) && matches(tag, plan.tag));
  check(matches(digest, plan.targetOci) && matches(hex, plan.upperSha256));
  check(Number.isSafeInteger(plan.maxAgeSeconds) && plan.maxAgeSeconds > 0);
  const members = plan.members;
  check(Array.isArray(members) && members.length > 0 && members.length <= 100);
  check(members.every(m => matches(id, m)) && new Set(members).size === members.length);
  check(Array.isArray(reports) && reports.length <= 100);
  const index = new Map();
  for (const report of reports) {
    validateReport(report);
    check(!index.has(report.id));
    index.set(report.id, report);
  }
  // A tag may narrow a frozen cohort. It can never add a machine to it.
  return {
    mode: "unverified-preview",
    promotionAllowed: false,
    devices: members.map(id => ({ id, reason: classify(plan, index.get(id)) })),
  };
}

function reply(status, body, headers = {}) {
  return Response.json(body, { status, headers: { "Cache-Control": "no-store", ...headers } });
}

export default {
  async fetch(request) {
    const url = new URL(request.url);
    if (url.pathname !== "/v1/preview" || url.search) return reply(404, { error: "not found" });
    if (request.method !== "POST") return reply(405, { error: "POST only" }, { Allow: "POST" });
    if (request.headers.get("content-type")?.split(";")[0].trim().toLowerCase() !== "application/json")
      return reply(415, { error: "JSON required" });
    if (!request.body) return reply(400, { error: "missing body" });
    try {
      const bytes = new Uint8Array(maxBytes);
      let count = 0;
      for await (const chunk of request.body) {
        if (count + chunk.length > maxBytes) return reply(413, { error: "preview too large" });
        bytes.set(chunk, count);
        count += chunk.length;
      }
      const text = new TextDecoder("utf-8", { fatal: true }).decode(bytes.subarray(0, count));
      return reply(200, preview(JSON.parse(text)));
    } catch {
      return reply(400, { error: "invalid preview" });
    }
  },
};
