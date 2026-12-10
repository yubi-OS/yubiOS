// Question 7 (DATAFLOW.md): do the Sierpinski-gasket measurements of the repository's
// spectral-standard identify the hierarchy when applied to the embedding itself?
// Frozen before the live run (this commit): lensed chart; reference k-NN graph with k = 8,
// symmetrized, unweighted; largest component; spectral-standard conventions where they exist
// (64 walkers, spread start rule, r2 gate 0.98, Einstein tolerance 0.10, series counting window
// ranks [n/8, n/2] on an 8-point log lattice). The walk ladder is the spectral-standard base
// ladder divided by 4 ([1,2,3,4,6,9,13,20] after rounding the first three steps to 1,2,3),
// because a k-NN graph of a few hundred references has a diameter of a few hops, and the
// image ladder (16..256 steps) would sit entirely beyond saturation; changed before any run.
// All three exponents use the graph's own (chemical) metric, so the Einstein relation
// d_s = 2 d_l / d_w is self-consistent: d_l from ball growth, d_w from hop MSD of random
// walks (fit where the RMS hop distance stays within half the diameter), d_s from Laplacian
// eigenvalue counting. Pure and dependency-free; pasted with core.mjs into the sandbox.

import { dot, jacobi, lens, mulberry32, shuffleIn, unit } from "./core.mjs";

export function knnGraph(A, idx, k) {
  const n = idx.length, nb = idx.map(() => new Set());
  for (let a = 0; a < n; a++) {
    const sims = [];
    for (let b = 0; b < n; b++) if (b !== a) sims.push([dot(A[idx[a]], A[idx[b]]), b]);
    sims.sort((x, y) => y[0] - x[0]);
    for (const [, b] of sims.slice(0, k)) { nb[a].add(b); nb[b].add(a); }
  }
  return nb.map((s) => [...s]);
}

export function bfs(adj, s) {
  const d = new Array(adj.length).fill(-1), queue = [s];
  d[s] = 0;
  for (let h = 0; h < queue.length; h++) for (const v of adj[queue[h]]) if (d[v] < 0) { d[v] = d[queue[h]] + 1; queue.push(v); }
  return d;
}

// Restrict to the largest connected component, relabelled 0..m-1.
export function largestComponent(adj) {
  const seen = new Array(adj.length).fill(false);
  let best = [];
  for (let s = 0; s < adj.length; s++) {
    if (seen[s]) continue;
    const d = bfs(adj, s), comp = [];
    d.forEach((x, i) => { if (x >= 0) { comp.push(i); seen[i] = true; } });
    if (comp.length > best.length) best = comp;
  }
  const map = new Map(best.map((v, i) => [v, i]));
  return { nodes: best, adj: best.map((v) => adj[v].filter((u) => map.has(u)).map((u) => map.get(u))) };
}

function fit(pts) {
  const n = pts.length;
  if (n < 3) return { slope: null, r2: null, points: n };
  const mx = pts.reduce((s, p) => s + p[0], 0) / n, my = pts.reduce((s, p) => s + p[1], 0) / n;
  let sxy = 0, sxx = 0, syy = 0;
  for (const [x, y] of pts) { sxy += (x - mx) * (y - my); sxx += (x - mx) ** 2; syy += (y - my) ** 2; }
  return { slope: sxy / sxx, r2: (sxy * sxy) / (sxx * syy), points: n };
}

export function graphExponents(adj, seed, withSpectrum) {
  const n = adj.length;
  const starts = Array.from({ length: Math.min(64, n) }, (_, i) => Math.floor((i * n) / Math.min(64, n)));
  const dist = starts.map((s) => bfs(adj, s));
  const diameter = Math.max(...dist.map((d) => Math.max(...d)));
  // Mass (chemical) dimension: mean ball size N(r) ~ r^{d_l} while N(r) < n / 2.
  const ball = [];
  for (let r = 1; r <= diameter; r++) {
    const N = dist.reduce((s, d) => s + d.filter((x) => x <= r).length, 0) / dist.length;
    if (N >= n / 2) break;
    ball.push([Math.log(r), Math.log(N)]);
  }
  const dl = fit(ball);
  // Walk dimension: hop MSD of simple random walks on the pinned ladder.
  const ladder = [1, 2, 3, 4, 6, 9, 13, 20];
  const rnd = mulberry32(seed), msd = ladder.map(() => 0);
  starts.forEach((s, w) => {
    let v = s, t = 0;
    ladder.forEach((T, j) => {
      for (; t < T; t++) v = adj[v][Math.floor(rnd() * adj[v].length)];
      msd[j] += dist[w][v] ** 2 / starts.length;
    });
  });
  const walkPts = ladder.map((T, j) => [Math.log(T), Math.log(msd[j])]).filter((_, j) => Math.sqrt(msd[j]) <= diameter / 2);
  const w = fit(walkPts);
  const out = { nodes: n, edges: adj.reduce((s, a) => s + a.length, 0) / 2, diameter,
    d_l: dl.slope, d_l_r2: dl.r2, d_l_points: dl.points,
    d_w: w.slope ? 2 / w.slope : null, d_w_r2: w.r2, d_w_points: w.points, msd: ladder.map((T, j) => [T, msd[j]]) };
  if (withSpectrum) {
    const Lap = adj.map((nbr, i) => { const row = new Array(n).fill(0); row[i] = nbr.length; for (const j of nbr) row[j] -= 1; return row; });
    const lam = jacobi(Lap).values.slice().sort((a, b) => a - b);
    const lo = Math.max(2, Math.floor(n / 8)), hi = Math.floor(n / 2);
    const ranks = [...new Set(Array.from({ length: 8 }, (_, i) => Math.round(lo * Math.pow(hi / lo, i / 7))))];
    const sp = fit(ranks.map((r) => [Math.log(lam[r - 1]), Math.log(r)]));
    out.d_s = sp.slope ? 2 * sp.slope : null; out.d_s_r2 = sp.r2; out.spectral_gap = lam[1];
    out.einstein = einstein(out.d_s, out.d_l, out.d_w, { d_s: out.d_s_r2, d_l: out.d_l_r2, d_w: out.d_w_r2 });
  }
  return out;
}

export function einstein(ds, dl, dw, r2s) {
  if (![ds, dl, dw].every((v) => v !== null && Number.isFinite(v))) return { verdict: "insufficient", reason: "missing exponent" };
  const low = Object.entries(r2s).filter(([, v]) => !Number.isFinite(v) || v < 0.98).map(([k]) => k);
  const two = (2 * dl) / dw, delta = ds - two;
  return { two_d_l_over_d_w: two, delta, verdict: low.length ? "insufficient" : Math.abs(delta) <= 0.1 ? "consistent" : "inconsistent", low_confidence: low };
}

// spec = { X, ref, paths } (treeSpec). B draws of root-family labels shuffled among references.
export function analyzeGraphDim(spec) {
  const seed = spec.seed || 20261130, B = spec.B || 19, k = 8;
  const X = spec.X.map(unit), ref = spec.ref, Y = lens(X, ref).Y;
  const whole = largestComponent(knnGraph(Y, ref, k));
  const out = { chart: "lensed", k, references: ref.length, all: { component: whole.nodes.length, ...graphExponents(whole.adj, seed, true) } };
  const root = ref.map((r) => spec.paths[r][1]);
  const families = (labels, withSpectrum) => {
    const res = {};
    for (const f of [...new Set(labels)].sort()) {
      const idx = ref.filter((_, a) => labels[a] === f);
      if (idx.length < 16) continue;
      const g = largestComponent(knnGraph(Y, idx, k));
      res[f] = { references: idx.length, component: g.nodes.length, ...graphExponents(g.adj, seed, withSpectrum) };
      delete res[f].msd;
    }
    return res;
  };
  const sd = (fam, key) => {
    const v = Object.values(fam).map((x) => x[key]);
    if (v.length < 2 || !v.every(Number.isFinite)) return null;
    const m = v.reduce((s, x) => s + x, 0) / v.length;
    return Math.sqrt(v.reduce((s, x) => s + (x - m) ** 2, 0) / (v.length - 1));
  };
  out.families = families(root, true);
  const keys = ["d_l", "d_w"];
  const obs = Object.fromEntries(keys.map((key) => [key, sd(out.families, key)]));
  const rnd = mulberry32(seed + 7), draws = [];
  for (let b = 0; b < B; b++) {
    const f = families(shuffleIn(root.slice(), rnd), false);
    draws.push(Object.fromEntries(keys.map((key) => [key, sd(f, key)])));
  }
  out.family_spread = { d_s: { status: "not_tested" } };
  for (const key of keys) {
    const v = draws.map((d) => d[key]).filter(Number.isFinite);
    const base = { observed_sd: obs[key], valid_draws: v.length, requested_draws: B };
    if (obs[key] === null || v.length !== B || B < 2) {
      out.family_spread[key] = { ...base, status: "unscorable", null_mean: null, z: null, p: null };
      continue;
    }
    const m = v.reduce((s, x) => s + x, 0) / B, s2 = Math.sqrt(v.reduce((s, x) => s + (x - m) ** 2, 0) / (B - 1));
    out.family_spread[key] = { ...base, status: "scored", null_mean: m, z: s2 > 0 ? (obs[key] - m) / s2 : null, p: (1 + v.filter((x) => x >= obs[key]).length) / (B + 1) };
  }
  return out;
}
