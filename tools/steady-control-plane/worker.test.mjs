// SPDX-License-Identifier: LGPL-2.1-or-later
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import worker, { preview } from "./worker.mjs";
import { fromQuarry } from "./quarry-preview.mjs";

const sample = () => JSON.parse(readFileSync(new URL("./example.json", import.meta.url), "utf8"));
function send(body, path = "/v1/preview", method = "POST", type = "application/json") {
  return worker.fetch(new Request("https://localhost" + path, {
    body, method, headers: { "Content-Type": type },
  }));
}

test("preview freezes membership and separates stale from missing", async () => {
  const input = sample();
  input.reports.push({ ...input.reports[0], id: "extra" });
  const response = await send(JSON.stringify(input));
  assert.equal(response.status, 200);
  assert.equal(response.headers.get("Cache-Control"), "no-store");
  assert.deepEqual(await response.json(), {
    mode: "unverified-preview", promotionAllowed: false,
    devices: [
      { id: "lab-01", reason: "owner-review" },
      { id: "lab-02", reason: "stale" },
      { id: "lab-03", reason: "missing-report" },
    ],
  });
});

for (const [name, change, expected] of [
  ["wrong board architecture", r => r.arch = "amd64", "scope-mismatch"],
  ["wrong ring", r => r.tags = ["ring=prod"], "scope-mismatch"],
  ["owner enrollment pending", r => r.lockdown = false, "check-owner-enrollment"],
  ["writable usr", r => r.runtime.usr_ro_enforced = false, "check-usr"],
  ["upper drift", r => r.runtime.usr_upper_sha256 = "9".repeat(64), "check-usr"],
  ["missing IMA", r => r.runtime.ima_ascii_sha256 = "", "check-ima"],
  ["bypass", r => r.runtime.ima_tpm_bypass = true, "check-ima"],
  ["unknown bypass", r => r.runtime.ima_tpm_bypass = null, "check-ima"],
  ["matching OCI still needs boot evidence", (r, p) => r.oci = p.targetOci, "check-boot-evidence"],
]) {
  test(name, () => {
    const { plan, reports } = sample();
    change(reports[0], plan);
    const result = preview({ plan, reports });
    assert.equal(result.devices[0].reason, expected);
    assert.equal(result.promotionAllowed, false);
  });
}

test("reject ambiguous, unpinned or out-of-contract data without echoing values", async () => {
  for (const mutate of [
    x => x.reports.push(x.reports[0]),
    x => x.reports[0].tags.push("ring=prod"),
    x => x.plan.members.push("lab-01"),
    x => x.plan.members = [],
    x => x.plan.targetOci = "latest",
    x => x.reports[0].ageSeconds = -1,
    x => x.reports[0].runtime.evidence_version = 1,
    x => x.reports[0].runtime.usr_upper_count = false,
    x => x.plan.privateKey = "sentinel",
    x => x.plan.command = "sentinel",
    x => x.promotionAllowed = true,
  ]) {
    const input = sample();
    mutate(input);
    const response = await send(JSON.stringify(input));
    assert.equal(response.status, 400);
    assert.deepEqual(await response.json(), { error: "invalid preview" });
  }
});

test("only a bounded JSON preview is exposed", async () => {
  assert.equal((await send("{}", "/v1/apply")).status, 404);
  assert.equal((await send(undefined, "/v1/preview", "GET")).status, 405);
  assert.equal((await send("{}", "/v1/preview", "POST", "text/plain")).status, 415);
  assert.equal((await send("{")).status, 400);
  assert.equal((await send(" ".repeat(65537))).status, 413);
});

test("operator adapter uses Quarry for a fixed plan target, never sysupdate", () => {
  const { plan, reports } = sample();
  const calls = [];
  const result = fromQuarry(reports, "/lab/config.toml", (file, args, opts) => {
    assert.equal(file, "quarry");
    assert.equal(opts.env.QUARRY_CLIENT_CONFIG, "/lab/config.toml");
    calls.push(args);
    return JSON.stringify(plan);
  });
  assert.deepEqual(calls, [["client", "refresh"], ["client", "fetch", "--output=-", "scp-plan.json"]]);
  assert.deepEqual(result, preview(sample()));
});

test("missing configuration or a failed refresh/fetch stops preview", () => {
  assert.throws(() => fromQuarry([], undefined), /QUARRY_CLIENT_CONFIG/);
  for (const failure of ["refresh", "fetch"]) {
    assert.throws(() => fromQuarry([], "/lab/config.toml", (_, args) => {
      if (args[1] === failure) throw new Error("quarry failed");
    }), /quarry failed/);
  }
});
