// Question 8 (DATAFLOW.md): does a ladder of greedy packings identify the ontology's hierarchy?
// Pure and dependency-free, like core.mjs, and pasted with it into the Cloudflare sandbox.

import { dot, lens, mulberry32, shuffleIn, unit } from "./core.mjs";
import { nmi } from "./hierarchy.mjs";

// Greedy maximal packing at chord eps over the references in their frozen order (Paper IV).
export function packCentres(C, ref, eps) {
  const kept = [], lim = 1 - (eps * eps) / 2;
  for (const r of ref) if (kept.every((c) => C[r][c] <= lim)) kept.push(r);
  return kept;
}

export function packingLadder(X, ref, field, paths, B, seed) {
  const C = X.map((a) => X.map((b) => dot(a, b)));
  const chords = Array.from({ length: 16 }, (_, k) => 1.4 * Math.pow(0.9, k));
  const cellOf = (centres) => (i) => { let best = -Infinity, arg = -1; for (const c of centres) if (C[i][c] > best) { best = C[i][c]; arg = c; } return arg; };
  const ladder = chords.map((eps) => { const centres = packCentres(C, ref, eps); return { eps, centres, cell: cellOf(centres) }; });
  const N = ladder.map((l) => l.centres.length);
  // Packing dimension: slope of log N against log(1/eps) where 1 < N < |ref|.
  const pts = ladder.filter((l) => l.centres.length > 1 && l.centres.length < ref.length).map((l) => [Math.log(1 / l.eps), Math.log(l.centres.length)]);
  const mx = pts.reduce((s, p) => s + p[0], 0) / pts.length, my = pts.reduce((s, p) => s + p[1], 0) / pts.length;
  const slope = pts.reduce((s, p) => s + (p[0] - mx) * (p[1] - my), 0) / pts.reduce((s, p) => s + (p[0] - mx) ** 2, 0);
  // Nesting: share of reference cells at the finer chord whose members sit in one coarser cell.
  const nesting = ladder.slice(1).map((fine, j) => {
    const coarse = ladder[j], groups = new Map();
    for (const r of ref) { const f = fine.cell(r); if (!groups.has(f)) groups.set(f, new Set()); groups.get(f).add(coarse.cell(r)); }
    return [...groups.values()].filter((s) => s.size === 1).length / groups.size;
  });
  const Lmax = Math.max(...paths.map((p) => p.length - 1));
  const levels = [];
  const rnd = mulberry32(seed);
  for (let L = 1; L < Lmax; L++) {
    const nodes = new Set(ref.filter((r) => paths[r].length > L).map((r) => paths[r][L])).size;
    let j = 0;
    for (let k = 1; k < ladder.length; k++) if (Math.abs(N[k] - nodes) < Math.abs(N[j] - nodes)) j = k;
    const items = field.filter((q) => paths[q].length > L + 1);
    const cells = items.map(ladder[j].cell), lab = items.map((q) => paths[q][L]);
    const obs = nmi(cells, lab), draws = [];
    for (let b = 0; b < B; b++) draws.push(nmi(cells, shuffleIn(lab.slice(), rnd)));
    const mean = draws.reduce((s, v) => s + v, 0) / B, sd = Math.sqrt(draws.reduce((s, v) => s + (v - mean) ** 2, 0) / (B - 1));
    // Placement: the majority level-L label among the references in the item's cell.
    const vote = new Map();
    for (const r of ref) if (paths[r].length > L) { const c = ladder[j].cell(r); if (!vote.has(c)) vote.set(c, new Map()); const m = vote.get(c); m.set(paths[r][L], (m.get(paths[r][L]) || 0) + 1); }
    let correct = 0;
    items.forEach((q, a) => { const m = vote.get(cells[a]); if (m) { const top = [...m].sort((x, y) => y[1] - x[1])[0][0]; if (top === lab[a]) correct++; } });
    levels.push({ level: L, ontology_nodes: nodes, chord: ladder[j].eps, centres: N[j], items: items.length, nmi: obs, null_mean: mean, z: sd > 0 ? (obs - mean) / sd : null, p: (1 + draws.filter((v) => v >= obs).length) / (B + 1), majority_correct: correct });
  }
  return { chords, centres: N, packing_dimension: slope, fit_points: pts.length, nesting, levels };
}

// spec = { X, ref, paths, leak, B, seed } (treeSpec from sources.mjs).
export function analyzePacking(spec) {
  const B = spec.B || 199, seed = spec.seed || 20261130;
  const X = spec.X.map(unit), ref = spec.ref, refSet = new Set(ref);
  const field = X.map((_, i) => i).filter((i) => !refSet.has(i));
  const clean = field.filter((i) => !spec.leak[i]);
  const L = lens(X, ref);
  const out = { n: X.length, references: ref.length, field: field.length, control_field: clean.length, lens_power: L.s };
  for (const [name, A] of [["native", X], ["lensed", L.Y]]) {
    out[name] = packingLadder(A, ref, field, spec.paths, B, seed);
    out[name + " control"] = { levels: packingLadder(A, ref, clean, spec.paths, B, seed).levels };
  }
  return out;
}
