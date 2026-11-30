// node tools/rbf-kernel/field.mjs <input.json>
// input: {G, ref, levels, tree?, perms?, seed?, ks?} -> JSON report on stdout (field-core.js)
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const { rbfMeasureField } = require("./field-core.js");

const input = JSON.parse(readFileSync(process.argv[2], "utf8"));
process.stdout.write(JSON.stringify(rbfMeasureField(input)) + "\n");
