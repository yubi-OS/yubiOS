// Replay the actual S7 map. No nested answers enter the fit.
import {readFileSync} from 'node:fs';
import {placement} from './core.mjs';
const [fit, test] = JSON.parse(readFileSync(0, 'utf8'));
const frame = placement(fit, fit.map((_, i) => i));
const gap = row => Math.hypot(...frame.toS2(row).map((v,j) => v-frame.pole[j]));
const points = test.map(row => ({
  xyz: frame.toS2(row), gap:gap(row),
  steps:row.map((v,j) => v ? null : gap(row.map((w,k) => j===k ? 1 : w))-gap(row))
}));
console.log(JSON.stringify({pole:frame.pole, scale:frame.scale, points}));
