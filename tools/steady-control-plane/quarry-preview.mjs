// SPDX-License-Identifier: LGPL-2.1-or-later
// Run only on the operator's workstation. The Worker never starts a process.
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { isAbsolute } from "node:path";
import { preview } from "./worker.mjs";

export function fromQuarry(reports, config, run = execFileSync) {
  if (!config || !isAbsolute(config)) throw new Error("Set an absolute QUARRY_CLIENT_CONFIG");
  const opts = { timeout: 30000, maxBuffer: 65536, encoding: "utf8",
    env: { ...process.env, QUARRY_CLIENT_CONFIG: config } };
  run("quarry", ["client", "refresh"], opts);
  // Wait for successful exit (including target verification) before consuming stdout.
  const raw = run("quarry", ["client", "fetch", "--output=-", "scp-plan.json"], opts);
  return preview({ plan: JSON.parse(raw), reports });
}

if (import.meta.main) {
  const { reports } = JSON.parse(readFileSync(new URL("./example.json", import.meta.url), "utf8"));
  console.log(JSON.stringify(fromQuarry(reports, process.env.QUARRY_CLIENT_CONFIG), null, 2));
}
