// rbf-field core: the five-paper data flow with RBF kernels at each stage.
// Pure and dependency-free. It runs unchanged in Node and inside the Cloudflare API sandbox,
// which forbids eval and network access, so nothing here reads files, fetches or caches.
// Every input arrives as unit-normalizable embedding rows; nothing is synthesized.

export function mulberry32(seed) {
  let a = seed >>> 0;
  return function () {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export function shuffleIn(a, rnd) {
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(rnd() * (i + 1));
    const t = a[i]; a[i] = a[j]; a[j] = t;
  }
  return a;
}

export function dot(a, b) {
  let s = 0;
  for (let i = 0; i < a.length; i++) s += a[i] * b[i];
  return s;
}

export function unit(v) {
  const n = Math.sqrt(dot(v, v));
  if (!(n > 0)) throw new RangeError("zero vector");
  return v.map((x) => x / n);
}

export function median(xs) {
  const s = xs.slice().sort((a, b) => a - b);
  const m = s.length >> 1;
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
}

// Cyclic Jacobi for a symmetric matrix. Returns eigenvalues in descending order and the
// matching unit eigenvectors, plus the largest residual |A v - lambda v| as a run-time check.
export function jacobi(A0) {
  const n = A0.length;
  const A = A0.map((r) => Array.from(r));
  const V = Array.from({ length: n }, (_, i) => Array.from({ length: n }, (_, j) => (i === j ? 1 : 0)));
  for (let sweep = 0; sweep < 100; sweep++) {
    let off = 0, diag = 0;
    for (let p = 0; p < n; p++) {
      diag += A[p][p] * A[p][p];
      for (let q = p + 1; q < n; q++) off += A[p][q] * A[p][q];
    }
    if (off <= 1e-26 * Math.max(diag, 1e-300)) break;
    for (let p = 0; p < n; p++) {
      for (let q = p + 1; q < n; q++) {
        const apq = A[p][q];
        if (apq === 0) continue;
        const theta = (A[q][q] - A[p][p]) / (2 * apq);
        const t = (theta >= 0 ? 1 : -1) / (Math.abs(theta) + Math.sqrt(theta * theta + 1));
        const c = 1 / Math.sqrt(t * t + 1), s = t * c;
        for (let k = 0; k < n; k++) {
          const akp = A[k][p], akq = A[k][q];
          A[k][p] = c * akp - s * akq;
          A[k][q] = s * akp + c * akq;
        }
        for (let k = 0; k < n; k++) {
          const apk = A[p][k], aqk = A[q][k];
          A[p][k] = c * apk - s * aqk;
          A[q][k] = s * apk + c * aqk;
        }
        for (let k = 0; k < n; k++) {
          const vkp = V[k][p], vkq = V[k][q];
          V[k][p] = c * vkp - s * vkq;
          V[k][q] = s * vkp + c * vkq;
        }
      }
    }
  }
  const order = Array.from({ length: n }, (_, i) => i).sort((i, j) => A[j][j] - A[i][i]);
  const values = order.map((i) => A[i][i]);
  const vectors = order.map((i) => V.map((r) => r[i]));
  let residual = 0;
  for (let t = 0; t < n; t++) {
    for (let r = 0; r < n; r++) {
      let s = 0;
      for (let k = 0; k < n; k++) s += A0[r][k] * vectors[t][k];
      residual = Math.max(residual, Math.abs(s - values[t] * vectors[t][r]));
    }
  }
  return { values, vectors, residual };
}

// Exact PCA of the reference rows through the dual (Gram) eigenproblem. Paper IV showed that
// seeded power iteration is not converged at D = 1024, so the frame here is exact.
// Signs are canonical: the largest-magnitude loading of each axis is positive (as in PR #340).
export function referenceFrame(X, ref, k) {
  const m = ref.length, D = X[0].length;
  const mu = new Array(D).fill(0);
  for (const i of ref) for (let j = 0; j < D; j++) mu[j] += X[i][j] / m;
  const C = ref.map((i) => X[i].map((x, j) => x - mu[j]));
  const G = C.map((a) => C.map((b) => dot(a, b)));
  const eig = jacobi(G);
  const total = eig.values.reduce((a, b) => a + Math.max(b, 0), 0);
  const axes = [];
  for (let t = 0; t < k; t++) {
    const ax = new Array(D).fill(0);
    for (let i = 0; i < m; i++) for (let j = 0; j < D; j++) ax[j] += eig.vectors[t][i] * C[i][j];
    let big = 0;
    for (let j = 1; j < D; j++) if (Math.abs(ax[j]) > Math.abs(ax[big])) big = j;
    const g = Math.sign(ax[big]) / Math.sqrt(dot(ax, ax));
    axes.push(ax.map((x) => x * g));
  }
  return { mu, axes, share: eig.values.slice(0, k).map((v) => v / total), eigen_residual: eig.residual };
}

export function scores(X, frame) {
  return X.map((x) => frame.axes.map((a) => {
    let s = 0;
    for (let j = 0; j < a.length; j++) s += a[j] * (x[j] - frame.mu[j]);
    return s;
  }));
}

// Paper V, eq. (lens): project to the tangent plane at the reference pole, dilate by the
// reference RMS power s, lift back. L_1 is the identity; the image has unit norm exactly.
export function lens(X, ref) {
  const D = X[0].length, m = ref.length;
  const mean = new Array(D).fill(0);
  for (const i of ref) for (let j = 0; j < D; j++) mean[j] += X[i][j] / m;
  const p = unit(mean);
  const W = X.map((x) => {
    const h = dot(x, p);
    if (1 + h < 1e-12) throw new RangeError("antipodal to the reference pole");
    return x.map((v, j) => (v - h * p[j]) / (1 + h));
  });
  const s = 1 / Math.sqrt(ref.reduce((a, i) => a + dot(W[i], W[i]), 0) / m);
  const Y = W.map((w) => {
    const u = s * s * dot(w, w);
    return w.map((v, j) => (2 * s * v + (1 - u) * p[j]) / (1 + u));
  });
  const normError = Math.max(...Y.map((y) => Math.abs(Math.sqrt(dot(y, y)) - 1)));
  return { Y, s, pole: p, normError };
}

export function sqdist(A) {
  const n = A.length;
  const D2 = Array.from({ length: n }, () => new Float64Array(n));
  for (let i = 0; i < n; i++) {
    for (let j = i + 1; j < n; j++) {
      let s = 0;
      const a = A[i], b = A[j];
      for (let k = 0; k < a.length; k++) { const d = a[k] - b[k]; s += d * d; }
      D2[i][j] = D2[j][i] = s;
    }
  }
  return D2;
}

export function pairValues(M, idx) {
  const v = [];
  for (let a = 0; a < idx.length; a++) for (let b = a + 1; b < idx.length; b++) v.push(M[idx[a]][idx[b]]);
  return v;
}

// Gaussian RBF k = exp(-gamma * |x - y|^2). On the unit sphere |x - y|^2 = 2 - 2 x.y, so this is
// the von Mises-Fisher kernel with concentration kappa = 2 gamma (up to the constant e^{-2 gamma}).
export function rbf(D2, gamma) {
  return D2.map((r) => Float64Array.from(r, (v) => Math.exp(-gamma * v)));
}

// Median heuristic frozen on reference pairs: sigma = median chord, gamma = 1 / (2 sigma^2).
export function medianGamma(D2, ref) {
  return 1 / (2 * median(pairValues(D2, ref)));
}

// Kernel group statistic T = mean K over same-label pairs - mean K over different-label pairs,
// restricted to pairs inside one stratum when strata are given. With K = -|x - y|^2 this is
// PR #340's gap. With an RBF kernel this measures similarity separation at a bandwidth.
// Pair-count weighting and the upper tail do not make this an omnibus k-sample test.
// Null: labels shuffled (within strata). Multiplicity: max standardized statistic over kernels.
export function groupTest(Ks, labels, idx, B, seed, strata) {
  const n = idx.length, I = [], J = [];
  for (let a = 0; a < n; a++) {
    for (let b = a + 1; b < n; b++) {
      if (strata && strata[idx[a]] !== strata[idx[b]]) continue;
      I.push(a); J.push(b);
    }
  }
  const vals = Ks.map((K) => Float64Array.from(I, (a, t) => K[idx[a]][idx[J[t]]]));
  const base = idx.map((i) => labels[i]);
  const stat = (lab) => {
    let w = 0;
    const sw = new Float64Array(Ks.length), sb = new Float64Array(Ks.length);
    for (let t = 0; t < I.length; t++) {
      const same = lab[I[t]] === lab[J[t]];
      if (same) w++;
      for (let k = 0; k < Ks.length; k++) {
        if (same) sw[k] += vals[k][t]; else sb[k] += vals[k][t];
      }
    }
    const b = I.length - w;
    if (w === 0 || b === 0) return null;
    return Array.from(sw, (x, k) => x / w - sb[k] / b);
  };
  const obs = stat(base);
  if (!obs) return { status: "no within or no between pairs" };
  const groups = new Map();
  idx.forEach((i, a) => {
    const key = strata ? strata[i] : 0;
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(a);
  });
  const rnd = mulberry32(seed);
  const draws = [];
  for (let r = 0; r < B; r++) {
    const lab = base.slice();
    for (const pos of groups.values()) {
      const vals2 = shuffleIn(pos.map((a) => base[a]), rnd);
      pos.forEach((a, t) => { lab[a] = vals2[t]; });
    }
    draws.push(stat(lab));
  }
  const mean = obs.map((_, k) => draws.reduce((s, d) => s + d[k], 0) / B);
  const sd = obs.map((_, k) => Math.sqrt(draws.reduce((s, d) => s + (d[k] - mean[k]) ** 2, 0) / (B - 1)));
  const z = obs.map((o, k) => (sd[k] > 0 ? (o - mean[k]) / sd[k] : null));
  const maxima = draws.map((d) => Math.max(...d.map((v, k) => (sd[k] > 0 ? (v - mean[k]) / sd[k] : -Infinity))));
  return {
    pairs: I.length,
    within_pairs: I.filter((a, t) => base[a] === base[J[t]]).length,
    kernels: obs.map((o, k) => ({
      T: o, null_mean: mean[k], null_sd: sd[k], z: z[k],
      p: (1 + draws.filter((d) => d[k] >= o).length) / (B + 1),
      p_max_adjusted: z[k] === null ? null : (1 + maxima.filter((m) => m >= z[k] - 1e-12).length) / (B + 1),
    })),
  };
}

// Centered kernel alignment between a kernel and a target similarity (e.g. ontology LCA depth),
// computed on the local n x n block for the rows in idx.
function centered(M, idx) {
  const n = idx.length;
  const C = idx.map((i) => Float64Array.from(idx, (j) => M[i][j]));
  const row = C.map((r) => r.reduce((a, b) => a + b, 0) / n);
  const all = row.reduce((a, b) => a + b, 0) / n;
  for (let a = 0; a < n; a++) for (let b = 0; b < n; b++) C[a][b] += all - row[a] - row[b];
  const norm = Math.sqrt(C.reduce((s, r) => s + r.reduce((t, x) => t + x * x, 0), 0));
  return { C, norm };
}

function alignedSum(Kc, Tc, perm) {
  let s = 0;
  for (let a = 0; a < Kc.C.length; a++) {
    const kr = Kc.C[a], tr = Tc.C[perm[a]];
    for (let b = 0; b < kr.length; b++) s += kr[b] * tr[perm[b]];
  }
  return s / (Kc.norm * Tc.norm);
}

export function alignment(K, T, idx) {
  const id = idx.map((_, a) => a);
  return alignedSum(centered(K, idx), centered(T, idx), id);
}

// Null: the tree target is relabelled by a random permutation of items, which keeps the shape
// of the hierarchy and the geometry and breaks only their correspondence. Centering commutes
// with the permutation, so each draw is a permuted inner product of the centered blocks.
export function alignmentTest(Ks, T, idx, B, seed) {
  const Tc = centered(T, idx), Kcs = Ks.map((K) => centered(K, idx));
  const id = idx.map((_, a) => a);
  const obs = Kcs.map((Kc) => alignedSum(Kc, Tc, id));
  const rnd = mulberry32(seed);
  const draws = [];
  for (let r = 0; r < B; r++) {
    const perm = shuffleIn(id.slice(), rnd);
    draws.push(Kcs.map((Kc) => alignedSum(Kc, Tc, perm)));
  }
  const mean = obs.map((_, k) => draws.reduce((s, d) => s + d[k], 0) / B);
  const sd = obs.map((_, k) => Math.sqrt(draws.reduce((s, d) => s + (d[k] - mean[k]) ** 2, 0) / (B - 1)));
  const maxima = draws.map((d) => Math.max(...d.map((v, k) => (v - mean[k]) / sd[k])));
  return obs.map((o, k) => {
    const z = (o - mean[k]) / sd[k];
    return {
      alignment: o, null_mean: mean[k], null_sd: sd[k], z,
      p: (1 + draws.filter((d) => d[k] >= o).length) / (B + 1),
      p_max_adjusted: (1 + maxima.filter((m) => m >= z - 1e-12).length) / (B + 1),
    };
  });
}

// Zhang's effective dimension of the kernel integral operator on the references:
// D(lambda) = sum_i mu_i / (mu_i + lambda), mu_i the eigenvalues of K_ref / m.
export function effectiveDimension(K, idx, lambdas) {
  const M = idx.map((i) => idx.map((j) => K[i][j]));
  const mu = jacobi(M).values.map((v) => Math.max(v, 0) / idx.length);
  return lambdas.map((l) => mu.reduce((a, x) => a + x / (x + l), 0));
}

// Column-shuffle null for the effective dimension: each coordinate is permuted across the
// reference rows independently and rows are renormalized, which keeps every coordinate's
// marginal and destroys the dependence between coordinates.
export function effectiveDimensionNull(X, ref, gamma, lambdas, B, seed) {
  const rnd = mulberry32(seed), D = X[0].length, m = ref.length;
  const out = [];
  for (let r = 0; r < B; r++) {
    const R = ref.map(() => new Array(D));
    for (let j = 0; j < D; j++) {
      const col = shuffleIn(ref.map((i) => X[i][j]), rnd);
      for (let a = 0; a < m; a++) R[a][j] = col[a];
    }
    const U = R.map(unit);
    const all = Array.from({ length: m }, (_, a) => a);
    out.push(effectiveDimension(rbf(sqdist(U), gamma), all, lambdas));
  }
  return lambdas.map((_, k) => {
    const v = out.map((d) => d[k]);
    const mean = v.reduce((a, b) => a + b, 0) / B;
    return { mean, sd: Math.sqrt(v.reduce((a, b) => a + (b - mean) ** 2, 0) / (B - 1)) };
  });
}

// Paper IV focal ladder on the reference bits and the deployed point-map placement
// (z-score bits, PCA-2, stereographic lift at the deployed power 0.9 / max r).
export function focalFrame(X, ref, dmax) {
  const frame = referenceFrame(X, ref, dmax);
  const S = scores(X, frame);
  const thresholds = frame.axes.map((_, j) => {
    const col = ref.map((i) => S[i][j]).sort((a, b) => a - b);
    return col[Math.floor(col.length / 2)];
  });
  const bitsAll = S.map((r) => r.map((v, j) => (v > thresholds[j] ? 1 : 0)));
  const counts = [1];
  for (let d = 1; d <= dmax; d++) counts.push(new Set(ref.map((i) => bitsAll[i].slice(0, d).join(""))).size);
  const gains = counts.slice(1).map((c, d) => Math.log2(c) - Math.log2(counts[d]));
  let nstar = gains.findIndex((g) => g < 0.5);
  if (nstar < 0) nstar = dmax;
  return { frame, thresholds, bits: bitsAll.map((b) => b.slice(0, nstar)), counts, gains, nstar };
}

export function placement(bits, ref) {
  const d = bits[0].length, m = ref.length;
  const mu = new Array(d).fill(0), sd = new Array(d).fill(0);
  for (const i of ref) for (let j = 0; j < d; j++) mu[j] += bits[i][j] / m;
  for (const i of ref) for (let j = 0; j < d; j++) sd[j] += (bits[i][j] - mu[j]) ** 2 / m;
  for (let j = 0; j < d; j++) sd[j] = Math.sqrt(sd[j]) || 1;
  const z = (b) => b.map((x, j) => (x - mu[j]) / sd[j]);
  const Z = ref.map((i) => z(bits[i]));
  const C = Array.from({ length: d }, (_, a) => Array.from({ length: d }, (_, b) => Z.reduce((s, r) => s + r[a] * r[b], 0) / m));
  const eig = jacobi(C);
  const axes = [0, 1].map((t) => {
    const v = eig.vectors[t];
    let big = 0;
    for (let j = 1; j < d; j++) if (Math.abs(v[j]) > Math.abs(v[big])) big = j;
    return v.map((x) => x * Math.sign(v[big]));
  });
  const proj = (b) => { const zz = z(b); return axes.map((a) => dot(a, zz)); };
  const maxR = Math.max(1e-9, ...ref.map((i) => Math.hypot(...proj(bits[i]))));
  const scale = 0.9 / maxR;
  const toS2 = (b) => {
    const [u0, v0] = proj(b), u = u0 * scale, v = v0 * scale, den = 1 + u * u + v * v;
    return [2 * u / den, 2 * v / den, (u * u + v * v - 1) / den];
  };
  return { toS2, pole: toS2(new Array(d).fill(1)), scale };
}

function chord2(a, b) { return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2; }

// Paper I atom on the frozen placement, read three ways: chordal gap to the ideal pole (the
// deployed Delta), the RBF kernel to the pole, and the corpus MMD^2 to the pole point mass.
export function atoms(bits, ref, items, gammaMultipliers) {
  const P = placement(bits, ref);
  const pre = items.map((i) => P.toS2(bits[i]));
  const refPts = ref.map((i) => P.toS2(bits[i]));
  const medS2 = median(pairValues(sqdist(refPts), refPts.map((_, a) => a)));
  const per = items.map((i, a) => {
    const b = bits[i], dpre = Math.sqrt(chord2(pre[a], P.pole));
    let best = { flip: -1, dist: dpre, pt: pre[a] };
    for (let j = 0; j < b.length; j++) {
      if (b[j] !== 0) continue;
      const nb = b.slice(); nb[j] = 1;
      const pt = P.toS2(nb), dist = Math.sqrt(chord2(pt, P.pole));
      if (dist < best.dist) best = { flip: j, dist, pt };
    }
    return { dpre, best };
  });
  const out = { median_chord2_ref: medS2, items: items.length, improving: per.filter((x) => x.best.flip >= 0).length };
  out.min_delta_chord = Math.min(...per.map((x) => x.dpre - x.best.dist));
  out.sum_delta_chord = per.reduce((s, x) => s + x.dpre - x.best.dist, 0);
  out.kernels = gammaMultipliers.map((c) => {
    const g = c / (2 * medS2), k = (d2) => Math.exp(-g * d2);
    // Kernel argmax over the same candidates; agreement with the chordal argmin is a theorem.
    let agree = 0, minDK = Infinity, sumDK = 0, step = 0;
    items.forEach((i, a) => {
      const b = bits[i];
      let bk = { flip: -1, kv: k(per[a].dpre ** 2) };
      for (let j = 0; j < b.length; j++) {
        if (b[j] !== 0) continue;
        const nb = b.slice(); nb[j] = 1;
        const kv = k(chord2(P.toS2(nb), P.pole));
        if (kv > bk.kv) bk = { flip: j, kv };
      }
      if (bk.flip === per[a].best.flip) agree++;
      const dk = bk.kv - k(per[a].dpre ** 2);
      minDK = Math.min(minDK, dk); sumDK += dk;
      step += 2 - 2 * k(chord2(per[a].best.pt, pre[a]));
    });
    // MMD^2(P, delta_pole) = mean_ij k(x_i, x_j) - 2 mean_i k(x_i, pole) + 1.
    const mmd = (pts) => {
      const n = pts.length;
      let s = 0, t = 0;
      for (let a = 0; a < n; a++) { t += k(chord2(pts[a], P.pole)); for (let b = 0; b < n; b++) s += k(chord2(pts[a], pts[b])); }
      return s / (n * n) - 2 * t / n + 1;
    };
    const base = mmd(pre), moved = per.map((x) => x.best.pt);
    let singles = 0;
    for (let a = 0; a < pre.length; a++) {
      if (per[a].best.flip < 0) continue;
      const pts = pre.slice(); pts[a] = moved[a];
      singles += base - mmd(pts);
    }
    const joint = base - mmd(moved);
    return {
      gamma_multiplier: c, gamma: g, argmax_agrees_with_chordal_argmin: agree,
      min_delta_kernel: minDK, sum_delta_kernel: sumDK, mean_rkhs_step2: step / items.length,
      mmd2_before: base, mmd2_reduction_joint: joint, mmd2_reduction_sum_of_singles: singles,
      interaction: joint - singles,
    };
  });
  return out;
}

// A curve on the hypersphere S^{D-1}: Nadaraya-Watson in t (t from reference PC1), followed by
// projection back to the sphere. Compared with the reference mean direction and with the
// rank-1 PCA geodesic, on held-out rows.
export function sphereCurve(X, ref, field, frame, bandwidths) {
  const t = scores(X, { mu: frame.mu, axes: [frame.axes[0]] }).map((r) => r[0]);
  const lo = Math.min(...ref.map((i) => t[i])), hi = Math.max(...ref.map((i) => t[i]));
  const u = t.map((v) => (v - lo) / (hi - lo));
  const D = X[0].length;
  const chord = (a, b) => Math.sqrt(a.reduce((s, x, j) => s + (x - b[j]) ** 2, 0));
  const meanDir = unit(frame.mu);
  const resid = (f) => field.reduce((s, q) => s + chord(X[q], f(q)), 0) / field.length;
  const out = {
    mean_direction: resid(() => meanDir),
    pca_geodesic: resid((q) => unit(frame.mu.map((m, j) => m + t[q] * frame.axes[0][j]))),
    clipped: field.filter((q) => u[q] < 0 || u[q] > 1).length,
  };
  out.kernel_curve = bandwidths.map((h) => ({
    h,
    residual: resid((q) => {
      const v = new Array(D).fill(0);
      for (const r of ref) {
        const w = Math.exp(-((u[q] - u[r]) ** 2) / (2 * h * h));
        for (let j = 0; j < D; j++) v[j] += w * X[r][j];
      }
      return unit(v);
    }),
  }));
  return out;
}

// Mean squared between-group distance minus mean squared within-group distance, split into
// its centroid term and its dispersion term (exact for any group sizes).
export function gapDecomposition(A, labels, idx) {
  const groups = new Map();
  for (const i of idx) { if (!groups.has(labels[i])) groups.set(labels[i], []); groups.get(labels[i]).push(i); }
  const D = A[0].length, G = [...groups.values()];
  const mu = G.map((g) => { const m = new Array(D).fill(0); for (const i of g) for (let j = 0; j < D; j++) m[j] += A[i][j] / g.length; return m; });
  const S = G.map((g, c) => g.reduce((s, i) => s + A[i].reduce((t, x, j) => t + (x - mu[c][j]) ** 2, 0), 0));
  let W = 0, sw = 0, Bp = 0, sbC = 0, sbS = 0;
  G.forEach((g, c) => { W += g.length * (g.length - 1) / 2; sw += g.length * S[c]; });
  for (let a = 0; a < G.length; a++) {
    for (let b = a + 1; b < G.length; b++) {
      const na = G[a].length, nb = G[b].length;
      Bp += na * nb;
      sbC += na * nb * mu[a].reduce((t, x, j) => t + (x - mu[b][j]) ** 2, 0);
      sbS += nb * S[a] + na * S[b];
    }
  }
  return { gap: (sbC + sbS) / Bp - sw / W, centroid_term: sbC / Bp, dispersion_term: sbS / Bp - sw / W };
}

// For each item in idx: does its nearest other item (cosine, over pool) share each label?
export function nearestShares(G, idx, pool, labelSets) {
  const counts = Object.fromEntries(Object.keys(labelSets).map((k) => [k, 0]));
  for (const i of idx) {
    let best = -1;
    for (const j of pool) if (j !== i && (best < 0 || G[i][j] > G[i][best])) best = j;
    for (const [k, lab] of Object.entries(labelSets)) if (lab[i] !== null && lab[i] === lab[best]) counts[k]++;
  }
  return { items: idx.length, ...counts };
}

// The whole data flow on one bank. bank = { X (rows), ref, field, partitions, tree?, B?, seed? }.
export function analyze(bank) {
  const B = bank.B || 999, seed = bank.seed || 20261130;
  const X = bank.X.map(unit);
  const n = X.length, all = Array.from({ length: n }, (_, i) => i);
  const { ref, field } = bank;
  const native = referenceFrame(X, ref, 6);
  const L = lens(X, ref);
  const states = { native: X, powered: L.Y };
  const charts = {};
  for (const [state, A] of Object.entries(states)) {
    const pc = scores(A, native);
    charts[state + " ambient"] = A;
    charts[state + " PC1-2 plane"] = pc.map((r) => r.slice(0, 2));
    charts[state + " PC1-3 sphere"] = pc.map((r) => unit(r.slice(0, 3)));
  }
  const D2 = {}, gammas = {};
  for (const [name, A] of Object.entries(charts)) { D2[name] = sqdist(A); gammas[name] = medianGamma(D2[name], ref); }
  const multipliers = [0.25, 1, 4, 16];
  const kernels = [], kernelNames = [];
  for (const name of Object.keys(charts)) {
    for (const c of multipliers) { kernels.push(rbf(D2[name], c * gammas[name])); kernelNames.push(name + " rbf x" + c); }
  }
  // Paper V's ambient Gibbs scorer, exp(-(1 - q.r) / tau) at tau = 0.05, is this RBF at gamma = 10.
  for (const name of ["native ambient", "powered ambient"]) { kernels.push(rbf(D2[name], 1 / (2 * 0.05))); kernelNames.push(name + " rbf Paper V tau=0.05"); }
  const G = X.map((a) => X.map((b) => dot(a, b)));
  const negD2 = D2["native ambient"].map((r) => Float64Array.from(r, (v) => -v));
  const report = {
    n, references: ref.length, field: field.length,
    identities: {
      lens_unit_norm_max_error: L.normError,
      frame_eigen_residual: native.eigen_residual,
    },
    lens_power: L.s,
    reference_pc_share: native.share,
    median_heuristic_gamma: gammas,
    kernel_names: kernelNames,
    partitions: {},
  };
  // Chart fidelity: how much of the ambient RBF kernel each chart keeps, at matched multiplier.
  report.chart_alignment_with_native_ambient = {};
  for (const name of Object.keys(charts)) {
    report.chart_alignment_with_native_ambient[name] = multipliers.map((c) =>
      alignment(rbf(D2["native ambient"], c * gammas["native ambient"]), rbf(D2[name], c * gammas[name]), all));
  }
  for (const p of bank.partitions) {
    const idx = p.idx || field;
    const res = groupTest([G, negD2, ...kernels], p.labels, idx, B, seed, p.strata);
    if (res.kernels) {
      res.linear = res.kernels[0];
      res.sqdist = res.kernels[1];
      res.rbf = res.kernels.slice(2).map((r, k) => ({ kernel: kernelNames[k], ...r }));
      delete res.kernels;
      // The centroid/dispersion split is defined for the unstratified gap only.
      if (!p.strata) res.gap_decomposition_native_ambient = gapDecomposition(X, p.labels, idx);
    }
    report.partitions[p.name] = res;
  }
  if (bank.nearest) {
    const nn = bank.nearest, rnd = mulberry32(seed + 3);
    report.nearest_neighbour = nearestShares(G, nn.idx, all, nn.labels);
    // Null for each label: shuffle that label among the scored items, keep the geometry.
    report.nearest_neighbour.null = {};
    for (const [k, lab] of Object.entries(nn.labels)) {
      const draws = [];
      for (let r = 0; r < B; r++) {
        const perm = shuffleIn(nn.idx.map((i) => lab[i]), rnd), lab2 = lab.slice();
        nn.idx.forEach((i, a) => { lab2[i] = perm[a]; });
        draws.push(nearestShares(G, nn.idx, nn.idx, { x: lab2 }).x);
      }
      const obsWithin = nearestShares(G, nn.idx, nn.idx, { x: lab }).x;
      report.nearest_neighbour.null[k] = {
        observed_within_scored: obsWithin,
        mean: draws.reduce((a, b) => a + b, 0) / B,
        p: (1 + draws.filter((d) => d >= obsWithin).length) / (B + 1),
      };
    }
  }
  if (bank.tree) {
    const idx = bank.tree.idx || all;
    const amb = ["native ambient", "powered ambient"];
    const Ks = [], names = [];
    for (const name of amb) for (const c of multipliers) { Ks.push(rbf(D2[name], c * gammas[name])); names.push(name + " rbf x" + c); }
    report.hierarchy_alignment = alignmentTest([G, ...Ks], bank.tree.T, idx, B, seed + 1)
      .map((r, k) => ({ kernel: k === 0 ? "linear (cosine)" : names[k - 1], ...r }));
  }
  const lambdas = [1e-1, 1e-2, 1e-3];
  report.effective_dimension = (bank.dimMultipliers || [1, 4]).map((c) => {
    const g = c * gammas["native ambient"];
    const obs = effectiveDimension(rbf(D2["native ambient"], g), ref, lambdas);
    const nul = effectiveDimensionNull(X, ref, g, lambdas, bank.Bdim || 19, seed + 2);
    return { gamma_multiplier: c, lambdas, observed: obs, null: nul, z: obs.map((o, k) => (o - nul[k].mean) / nul[k].sd) };
  });
  const focal = focalFrame(X, ref, 6);
  report.focal = { prefix_counts: focal.counts, gains: focal.gains, n_star: focal.nstar };
  report.atoms = focal.nstar >= 2 ? atoms(focal.bits, ref, field, [0.25, 1, 4]) : { status: "n* < 2" };
  report.sphere_curve = sphereCurve(X, ref, field, native, [0.05, 0.1, 0.2]);
  return report;
}

// Preserve integer counts and seeds; round nonintegers to five significant digits, so the
// returned report stays small enough to read and commit. z already carries the spread.
export function summarize(x) {
  if (typeof x === "number") return Number.isSafeInteger(x) ? x : Number.isFinite(x) ? Number(x.toPrecision(5)) : null;
  if (Array.isArray(x)) return x.map(summarize);
  if (x && typeof x === "object") {
    const o = {};
    for (const [k, v] of Object.entries(x)) if (k !== "null_sd") o[k] = summarize(v);
    return o;
  }
  return x;
}

