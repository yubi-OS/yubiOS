// Question 6, completed: does the data's own ordering recognize the ontology's hierarchy?
// Pure and dependency-free, like core.mjs, and pasted with it into the Cloudflare sandbox.
// Every tree here is built without labels, so each label or item permutation null is exact.

import { dot, groupTest, jacobi, lens, median, mulberry32, pairValues, rbf, shuffleIn, sqdist, unit } from "./core.mjs";

// Top-k eigenpairs of a symmetric PSD matrix by block subspace iteration with modified
// Gram-Schmidt and a final Rayleigh-Ritz step: the solver Paper IV found reproduces exact
// PCA codes at D = 1024, at a fraction of a full Jacobi sweep on a large reference set.
export function topEigen(G, k, iters, seed) {
  const n = G.length, b = Math.min(n, k + 8), rnd = mulberry32(seed);
  let Q = Array.from({ length: b }, () => Array.from({ length: n }, () => rnd() - 0.5));
  const orth = (V) => {
    for (let a = 0; a < V.length; a++) {
      for (let c = 0; c < a; c++) { const p = dot(V[a], V[c]); for (let i = 0; i < n; i++) V[a][i] -= p * V[c][i]; }
      const nr = Math.sqrt(dot(V[a], V[a])); for (let i = 0; i < n; i++) V[a][i] /= nr;
    }
    return V;
  };
  const mul = (v) => G.map((row) => dot(row, v));
  Q = orth(Q);
  for (let t = 0; t < iters; t++) Q = orth(Q.map(mul));
  const GQ = Q.map(mul);
  const H = Q.map((qa) => GQ.map((gb) => dot(qa, gb)));
  const eig = jacobi(H);
  const vectors = eig.vectors.slice(0, k).map((w) => Array.from({ length: n }, (_, i) => w.reduce((s, x, a) => s + x * Q[a][i], 0)));
  const values = eig.values.slice(0, k);
  let residual = 0;
  vectors.forEach((v, t) => { const gv = mul(v); for (let i = 0; i < n; i++) residual = Math.max(residual, Math.abs(gv[i] - values[t] * v[i])); });
  return { values, vectors, residual };
}

// Reference PCA frame through the dual Gram matrix, solved by topEigen. Same sign convention
// as core.referenceFrame; the share is relative to the trace of the centered reference Gram.
export function referenceFrameBlock(X, ref, k, seed) {
  const m = ref.length, D = X[0].length;
  const mu = new Array(D).fill(0);
  for (const i of ref) for (let j = 0; j < D; j++) mu[j] += X[i][j] / m;
  const C = ref.map((i) => X[i].map((x, j) => x - mu[j]));
  const G = C.map((a) => C.map((b) => dot(a, b)));
  const trace = G.reduce((s, r, i) => s + r[i], 0);
  const eig = topEigen(G, k, 60, seed);
  const axes = eig.vectors.map((u) => {
    const ax = new Array(D).fill(0);
    for (let i = 0; i < m; i++) for (let j = 0; j < D; j++) ax[j] += u[i] * C[i][j];
    let big = 0;
    for (let j = 1; j < D; j++) if (Math.abs(ax[j]) > Math.abs(ax[big])) big = j;
    const g = Math.sign(ax[big]) / Math.sqrt(dot(ax, ax));
    return ax.map((x) => x * g);
  });
  return { mu, axes, share: eig.values.map((v) => v / trace), eigen_residual: eig.residual };
}

// Average-linkage (UPGMA) tree on a similarity matrix, returned as its cophenetic similarity:
// the similarity level at which two items first share a cluster. With an RBF kernel the tree
// depends on the bandwidth; with the cosine it is the linear-kernel tree.
export function upgmaCophenetic(K, idx) {
  const n = idx.length;
  const S = idx.map((i) => Float64Array.from(idx, (j) => K[i][j]));
  const size = new Array(n).fill(1), alive = new Array(n).fill(true), members = idx.map((_, a) => [a]);
  const coph = Array.from({ length: n }, () => new Float64Array(n));
  for (let step = 1; step < n; step++) {
    let best = -Infinity, A = -1, Bc = -1;
    for (let a = 0; a < n; a++) {
      if (!alive[a]) continue;
      const row = S[a];
      for (let b = a + 1; b < n; b++) if (alive[b] && row[b] > best) { best = row[b]; A = a; Bc = b; }
    }
    for (const i of members[A]) for (const j of members[Bc]) coph[i][j] = coph[j][i] = best;
    for (let c = 0; c < n; c++) {
      if (!alive[c] || c === A || c === Bc) continue;
      const v = (size[A] * S[A][c] + size[Bc] * S[Bc][c]) / (size[A] + size[Bc]);
      S[A][c] = S[c][A] = v;
    }
    size[A] += size[Bc]; members[A] = members[A].concat(members[Bc]); alive[Bc] = false;
  }
  return coph;
}

// Pearson correlation between a data tree and the ontology tree over item pairs (optionally only
// pairs inside one stratum). Null: items are permuted (within strata), which keeps both trees'
// shapes and breaks only their correspondence. A permutation within strata maps the scored pair
// set onto itself, so the ontology side's mean and variance are invariant and only the cross
// sum changes between draws.
export function treeCorrelation(A, T, idx, strata, B, seed) {
  const n = idx.length, I = [], J = [];
  for (let a = 0; a < n; a++) for (let b = a + 1; b < n; b++) {
    if (strata && strata[idx[a]] !== strata[idx[b]]) continue;
    I.push(a); J.push(b);
  }
  const m = I.length;
  const x = Float64Array.from(I, (a, t) => A[a][J[t]]);
  const Tl = new Float64Array(n * n);
  for (let a = 0; a < n; a++) for (let b = 0; b < n; b++) Tl[a * n + b] = T[idx[a]][idx[b]];
  let mx = 0, my = 0, sxx = 0, syy = 0;
  for (let t = 0; t < m; t++) { mx += x[t]; my += Tl[I[t] * n + J[t]]; }
  mx /= m; my /= m;
  for (let t = 0; t < m; t++) { const dx = x[t] - mx, dy = Tl[I[t] * n + J[t]] - my; sxx += dx * dx; syy += dy * dy; }
  const corr = (perm) => {
    let s = 0;
    for (let t = 0; t < m; t++) s += (x[t] - mx) * Tl[perm[I[t]] * n + perm[J[t]]];
    return s / Math.sqrt(sxx * syy);
  };
  const id = idx.map((_, a) => a);
  const obs = corr(id);
  const groups = new Map();
  idx.forEach((i, a) => { const k = strata ? strata[i] : 0; if (!groups.has(k)) groups.set(k, []); groups.get(k).push(a); });
  const rnd = mulberry32(seed), draws = [];
  for (let r = 0; r < B; r++) {
    const perm = id.slice();
    for (const pos of groups.values()) { const sh = shuffleIn(pos.slice(), rnd); pos.forEach((a, t) => { perm[a] = sh[t]; }); }
    draws.push(corr(perm));
  }
  const mean = draws.reduce((s2, v) => s2 + v, 0) / B;
  const sd = Math.sqrt(draws.reduce((s2, v) => s2 + (v - mean) ** 2, 0) / (B - 1));
  return { pairs: m, r: obs, null_mean: mean, z: (obs - mean) / sd, p: (1 + draws.filter((v) => v >= obs).length) / (B + 1) };
}

// Normalized mutual information (arithmetic-mean normalization) between two labelings.
export function nmi(a, b) {
  const n = a.length, ia = new Map(), ib = new Map();
  const xa = a.map((v) => { if (!ia.has(v)) ia.set(v, ia.size); return ia.get(v); });
  const xb = b.map((v) => { if (!ib.has(v)) ib.set(v, ib.size); return ib.get(v); });
  const na = new Array(ia.size).fill(0), nb = new Array(ib.size).fill(0), joint = new Map();
  for (let i = 0; i < n; i++) {
    na[xa[i]]++; nb[xb[i]]++;
    const k = xa[i] * ib.size + xb[i];
    joint.set(k, (joint.get(k) || 0) + 1);
  }
  const H = (c) => c.reduce((h, v) => (v ? h - (v / n) * Math.log(v / n) : h), 0);
  const ha = H(na), hb = H(nb);
  if (ha === 0 || hb === 0) return 0;
  let mi = 0;
  for (const [k, c] of joint) mi += (c / n) * Math.log((c * n) / (na[Math.floor(k / ib.size)] * nb[k % ib.size]));
  return mi / ((ha + hb) / 2);
}

// Which prefix depth d of the data's own code recognizes which ontology level L? Excess NMI over
// a label-permutation null, for every (d, L), on the items deep enough to have a level-L ancestor.
export function depthMap(codes, levels, dmax, Lmax, B, seed) {
  const rnd = mulberry32(seed), out = [];
  for (let L = 1; L <= Lmax; L++) {
    const idx = levels.map((l, i) => (l[L] !== undefined ? i : -1)).filter((i) => i >= 0);
    const lab = idx.map((i) => levels[i][L]);
    const row = [];
    for (let d = 1; d <= dmax; d++) {
      const pre = idx.map((i) => codes[i].slice(0, d));
      const obs = nmi(pre, lab);
      const draws = [];
      for (let r = 0; r < B; r++) draws.push(nmi(pre, shuffleIn(lab.slice(), rnd)));
      const mean = draws.reduce((s, v) => s + v, 0) / B;
      const sd = Math.sqrt(draws.reduce((s, v) => s + (v - mean) ** 2, 0) / (B - 1));
      row.push({ d, nmi: obs, excess: obs - mean, z: sd > 0 ? (obs - mean) / sd : null });
    }
    out.push({ level: L, items: idx.length, by_prefix: row });
  }
  return out;
}

// The hierarchy study on one bank: spec = { X, ref, paths, leak, names, B, Btree, Bmap, seed }.
export function analyzeTree(spec) {
  const seed = spec.seed || 20261130, B = spec.B || 499, Btree = spec.Btree || 199, Bmap = spec.Bmap || 199;
  const X = spec.X.map(unit), n = X.length, all = [...Array(n).keys()], ref = spec.ref;
  const dmax = 12;
  const frame = referenceFrameBlock(X, ref, dmax, seed);
  const S = X.map((x) => frame.axes.map((a) => { let s = 0; for (let j = 0; j < a.length; j++) s += a[j] * (x[j] - frame.mu[j]); return s; }));
  const thresholds = frame.axes.map((_, j) => { const c = ref.map((i) => S[i][j]).sort((a, b) => a - b); return c[Math.floor(c.length / 2)]; });
  const bits = S.map((r) => r.map((v, j) => (v > thresholds[j] ? 1 : 0)).join(""));
  const counts = [1];
  for (let d = 1; d <= dmax; d++) counts.push(new Set(ref.map((i) => bits[i].slice(0, d))).size);
  const gains = counts.slice(1).map((c, d) => Math.log2(c) - Math.log2(counts[d]));
  let nstar = gains.findIndex((g) => g < 0.5);
  if (nstar < 0) nstar = dmax;
  const L = lens(X, ref);
  const D2n = sqdist(X), D2p = sqdist(L.Y);
  const gn = 1 / (2 * median(pairValues(D2n, ref))), gp = 1 / (2 * median(pairValues(D2p, ref)));
  const G = X.map((a) => X.map((b) => dot(a, b)));
  const kernels = { "linear (cosine)": G, "native rbf x1": rbf(D2n, gn), "native rbf x4": rbf(D2n, 4 * gn), "powered rbf x4": rbf(D2p, 4 * gp) };
  const Ks = Object.values(kernels), names = Object.keys(kernels);
  const depth = spec.paths.map((p) => p.length - 1), Lmax = Math.max(...depth);
  const T = spec.paths.map((p) => spec.paths.map((q) => { let k = 0; while (k < p.length && k < q.length && p[k] === q[k]) k++; return k - 1; }));
  const root = spec.paths.map((p) => p[1]);
  const pick = (res) => (res.kernels ? { pairs: res.pairs, within_pairs: res.within_pairs, kernels: res.kernels.map((r, k) => ({ kernel: names[k], T: r.T, z: r.z, p_max_adjusted: r.p_max_adjusted })) } : res);
  const resolution = (items) => {
    const out = {};
    for (let Lv = 1; Lv <= Lmax; Lv++) {
      const labels = spec.paths.map((p) => (p.length > Lv ? p[Lv] : null));
      const strata = Lv > 1 ? spec.paths.map((p) => (p.length > Lv ? p[Lv - 1] : null)) : null;
      const idx = items.filter((i) => labels[i] !== null);
      out["depth " + Lv + (Lv > 1 ? " within depth " + (Lv - 1) : "")] = { items: idx.length, ...pick(groupTest(Ks, labels, idx, B, seed + Lv, strata)) };
    }
    return out;
  };
  const prefixTree = (d) => bits.map((a) => bits.map((b) => { let k = 0; while (k < d && a[k] === b[k]) k++; return k; }));
  const trees = { ["prefix code, d = n* = " + nstar]: prefixTree(nstar), "prefix code, d = 12": prefixTree(dmax) };
  for (const [k, K] of Object.entries(kernels)) trees["UPGMA on " + k] = upgmaCophenetic(K, all);
  const recognition = (items, only) => {
    const out = {};
    for (const [name, A] of Object.entries(trees)) {
      if (only && !only.includes(name)) continue;
      const sub = items.map((i) => items.map((j) => A[i][j]));
      out[name] = {
        all_pairs: treeCorrelation(sub, T, items, null, Btree, seed + 11),
        within_root_family: treeCorrelation(sub, T, items, root, Btree, seed + 12),
      };
    }
    return out;
  };
  const clean = all.filter((i) => !spec.leak[i]);
  const levels = spec.paths.map((p) => { const o = {}; for (let l = 1; l < p.length; l++) o[l] = p[l]; return o; });
  return {
    n, references: ref.length, max_depth: Lmax,
    items_by_depth: Object.fromEntries([...Array(Lmax + 1).keys()].slice(2).map((d) => [d, depth.filter((x) => x === d).length])),
    lexical_leak: { items_naming_an_ancestor: n - clean.length, control_items: clean.length },
    identities: { lens_unit_norm_max_error: L.normError, frame_eigen_residual: frame.eigen_residual },
    reference_pc_share: frame.share, lens_power: L.s, median_gamma: { native: gn, powered: gp },
    focal: { prefix_counts: counts, gains, n_star: nstar },
    resolution: resolution(all),
    recognition: recognition(all, null),
    depth_map: depthMap(bits, levels, dmax, Lmax, Bmap, seed + 21),
    control_without_lexical_leak: { resolution: resolution(clean), recognition: recognition(clean, [Object.keys(trees)[0], "UPGMA on native rbf x4", "UPGMA on powered rbf x4"]) },
    items: all.map((i) => [spec.names[i], spec.paths[i].join(">"), ref.includes(i) ? "R" : "F", spec.leak[i] ? 1 : 0, bits[i]]),
  };
}
