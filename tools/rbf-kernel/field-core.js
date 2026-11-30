// field-core.js -- RBF field measurement from a Gram matrix of unit vectors.
// Plain ES2020, no imports: the same text runs under Node (field.mjs) and is
// inlined verbatim into the Cloudflare run (build-cloudflare.mjs), so one source
// serves the offline replay and the live embedding.
//
// Every chart is derived from the native Gram matrix G (G[i][j] = x_i . x_j):
//   ambient-native   G itself
//   ambient-lensed   Paper V lens L_s about the normalized reference mean, power s = 1/RMS(w_ref)
//   sphere13-*       reference-fitted PCA scores 1..3, normalized to S^2 (native frame for both states, as PR 340)
//   plane12-*        reference-fitted PCA scores 1..2 on R^2
// Bandwidth: gamma_med = 1 / median(squared distance over reference pairs), per chart, frozen.
// Grid: gamma = gamma_med * 2^k, k = -4..4.
// Statistics on field rows only:
//   alignment  centered kernel-target alignment A(K, Y_level) per label level
//   tree       Pearson correlation of K_ij with -T_ij (ontology tree distance), if given
//   deff       Zhang effective dimension sum mu/(mu + 1/n) of K/n
// Nulls: one shared stream of label permutations over field rows (mulberry32 + Fisher-Yates),
// applied jointly to every level and to the tree matrix, so the hierarchy is kept intact.
// Max-adjusted p over (chart, gamma) per statistic family.

var RBF_FIELD_VERSION = "rbf-field/1";

function rbfMulberry32(a) { return function () { a |= 0; a = a + 0x6D2B79F5 | 0; var t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }

function rbfPermutation(n, rand) { var p = []; for (var i = 0; i < n; i++) p.push(i); for (var j = n - 1; j > 0; j--) { var k = Math.floor(rand() * (j + 1)); var t = p[j]; p[j] = p[k]; p[k] = t; } return p; }

function rbfJacobi(A) {
  var n = A.length, M = A.map(function (r) { return r.slice(); }), V = [];
  for (var i = 0; i < n; i++) { V.push(new Array(n).fill(0)); V[i][i] = 1; }
  for (var sweep = 0; sweep < 100; sweep++) {
    var off = 0, tot = 0;
    for (i = 0; i < n; i++) for (var j = 0; j < n; j++) { tot += M[i][j] * M[i][j]; if (i !== j) off += M[i][j] * M[i][j]; }
    if (off <= 1e-30 * Math.max(tot, 1e-300)) break;
    for (var p = 0; p < n; p++) for (var q = p + 1; q < n; q++) {
      if (Math.abs(M[p][q]) < 1e-300) continue;
      var th = (M[q][q] - M[p][p]) / (2 * M[p][q]);
      var t = (th >= 0 ? 1 : -1) / (Math.abs(th) + Math.sqrt(th * th + 1));
      var c = 1 / Math.sqrt(t * t + 1), s = t * c;
      for (var k = 0; k < n; k++) { var a = M[k][p], b = M[k][q]; M[k][p] = c * a - s * b; M[k][q] = s * a + c * b; }
      for (k = 0; k < n; k++) { a = M[p][k]; b = M[q][k]; M[p][k] = c * a - s * b; M[q][k] = s * a + c * b; }
      for (k = 0; k < n; k++) { a = V[k][p]; b = V[k][q]; V[k][p] = c * a - s * b; V[k][q] = s * a + c * b; }
    }
  }
  var idx = []; for (i = 0; i < n; i++) idx.push(i);
  idx.sort(function (x, y) { return M[y][y] - M[x][x]; });
  return { values: idx.map(function (i) { return M[i][i]; }), vectors: idx.map(function (i) { return V.map(function (r) { return r[i]; }); }) };
}

function rbfMedian(v) { var s = v.slice().sort(function (a, b) { return a - b; }); var m = s.length >> 1; return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; }

// Paper V lens, expressed through inner products only. Returns the lensed Gram,
// the cross Gram (lensed rows against native columns), the power s and pole affinities.
function rbfLens(G, ref) {
  var n = G.length, R = [], i, j;
  for (i = 0; i < n; i++) if (ref[i]) R.push(i);
  var mm = 0; for (i = 0; i < R.length; i++) for (j = 0; j < R.length; j++) mm += G[R[i]][R[j]];
  var mnorm = Math.sqrt(mm) / R.length;                  // |mean of references|
  var a = new Array(n);                                  // a_x = p . x
  for (i = 0; i < n; i++) { var s0 = 0; for (j = 0; j < R.length; j++) s0 += G[i][R[j]]; a[i] = s0 / R.length / mnorm; if (1 + a[i] <= 1e-12) throw new Error("antipodal projection"); }
  var w2 = a.map(function (h) { return (1 - h) / (1 + h); });   // |w_x|^2
  var r2 = 0; for (i = 0; i < R.length; i++) r2 += w2[R[i]]; r2 /= R.length;
  var s = 1 / Math.sqrt(r2), u = w2.map(function (x) { return s * s * x; });
  var GL = [], C = [];
  for (i = 0; i < n; i++) { GL.push(new Array(n)); C.push(new Array(n)); }
  for (i = 0; i < n; i++) for (j = 0; j < n; j++) {
    var ww = (G[i][j] - a[i] * a[j]) / ((1 + a[i]) * (1 + a[j]));
    GL[i][j] = (4 * s * s * ww + (1 - u[i]) * (1 - u[j])) / ((1 + u[i]) * (1 + u[j]));
    var wr = (G[i][j] - a[i] * a[j]) / (1 + a[i]);              // w_i . x_j
    C[i][j] = (2 * s * wr + (1 - u[i]) * a[j]) / (1 + u[i]);   // L(x_i) . x_j
  }
  return { GL: GL, C: C, power: s, a: a };
}

// Reference-fitted linear PCA through inner products. X is the cross Gram of the rows
// being scored against the native references' space (rows x n); G is the native Gram.
function rbfPcaFrame(G, ref, k) {
  var R = []; for (var i = 0; i < G.length; i++) if (ref[i]) R.push(i);
  var m = R.length, colMean = new Array(m).fill(0), all = 0;
  for (var a = 0; a < m; a++) for (var b = 0; b < m; b++) { colMean[b] += G[R[a]][R[b]] / m; all += G[R[a]][R[b]] / (m * m); }
  var Kc = [];
  for (a = 0; a < m; a++) { Kc.push(new Array(m)); for (b = 0; b < m; b++) Kc[a][b] = G[R[a]][R[b]] - colMean[a] - colMean[b] + all; }
  var e = rbfJacobi(Kc), alpha = [], lam = [];
  for (var c = 0; c < k; c++) {
    var v = e.vectors[c].slice(), best = 0;
    for (a = 1; a < m; a++) if (Math.abs(v[a]) > Math.abs(v[best]) + 1e-12) best = a;
    if (v[best] < 0) v = v.map(function (x) { return -x; });
    alpha.push(v); lam.push(e.values[c]);
  }
  var total = 0; for (a = 0; a < m; a++) total += Kc[a][a];
  return {
    R: R, colMean: colMean, all: all, alpha: alpha, lam: lam,
    explained: lam.map(function (l) { return l / total; }),
    score: function (X) {   // X: rows x n inner products with native vectors
      return X.map(function (row) {
        var rm = 0; for (var a = 0; a < m; a++) rm += row[R[a]] / m;
        var out = [];
        for (var c = 0; c < k; c++) { var s = 0; for (a = 0; a < m; a++) s += alpha[c][a] * (row[R[a]] - rm - colMean[a] + all); out.push(s / Math.sqrt(lam[c])); }
        return out;
      });
    }
  };
}

function rbfSqDistFromGram(K) { var n = K.length, D = []; for (var i = 0; i < n; i++) { D.push(new Array(n)); for (var j = 0; j < n; j++) D[i][j] = Math.max(0, K[i][i] + K[j][j] - 2 * K[i][j]); } return D; }
function rbfSqDistPoints(P) { var n = P.length, D = []; for (var i = 0; i < n; i++) { D.push(new Array(n)); for (var j = 0; j < n; j++) { var s = 0; for (var c = 0; c < P[i].length; c++) { var d = P[i][c] - P[j][c]; s += d * d; } D[i][j] = s; } } return D; }
function rbfNormalizeRows(P) { return P.map(function (r) { var s = Math.sqrt(r.reduce(function (t, x) { return t + x * x; }, 0)); return r.map(function (x) { return x / s; }); }); }

// The charts of one bank. Returns {name: {D2 (n x n), refGamma}}.
function rbfCharts(G, ref) {
  var n = G.length, L = rbfLens(G, ref), frame = rbfPcaFrame(G, ref, 3);
  var nat = frame.score(G), lensed = frame.score(L.C);
  var charts = {
    "ambient-native": rbfSqDistFromGram(G),
    "ambient-lensed": rbfSqDistFromGram(L.GL),
    "sphere13-native": rbfSqDistPoints(rbfNormalizeRows(nat)),
    "sphere13-lensed": rbfSqDistPoints(rbfNormalizeRows(lensed)),
    "plane12-native": rbfSqDistPoints(nat.map(function (r) { return r.slice(0, 2); })),
    "plane12-lensed": rbfSqDistPoints(lensed.map(function (r) { return r.slice(0, 2); }))
  };
  var out = {};
  Object.keys(charts).forEach(function (name) {
    var D = charts[name], v = [];
    for (var i = 0; i < n; i++) if (ref[i]) for (var j = i + 1; j < n; j++) if (ref[j]) v.push(D[i][j]);
    out[name] = { D2: D, gammaMed: 1 / rbfMedian(v) };
  });
  return { charts: out, power: L.power, explained: frame.explained, scores: { native: nat, lensed: lensed } };
}

function rbfCenter(K) {
  var n = K.length, rm = new Array(n).fill(0), all = 0, i, j;
  for (i = 0; i < n; i++) for (j = 0; j < n; j++) { rm[i] += K[i][j] / n; all += K[i][j] / (n * n); }
  var C = []; for (i = 0; i < n; i++) { C.push(new Array(n)); for (j = 0; j < n; j++) C[i][j] = K[i][j] - rm[i] - rm[j] + all; }
  return C;
}

// Centered kernel-target alignment with the label kernel Y_ij = [l_i == l_j].
// Since Kc is centered, <Kc, Yc> = <Kc, Y>; |Yc| depends only on class sizes (fixed under permutation).
function rbfLabelNorm(labels) {
  var n = labels.length, Y = [];
  for (var i = 0; i < n; i++) { Y.push(new Array(n)); for (var j = 0; j < n; j++) Y[i][j] = labels[i] === labels[j] ? 1 : 0; }
  var Yc = rbfCenter(Y), s = 0; for (i = 0; i < n; i++) for (j = 0; j < n; j++) s += Yc[i][j] * Yc[i][j];
  return Math.sqrt(s);
}
function rbfAlignment(Kc, kNorm, labels, yNorm, perm) {
  var n = labels.length, s = 0;
  for (var i = 0; i < n; i++) { var li = labels[perm[i]]; for (var j = 0; j < n; j++) if (labels[perm[j]] === li) s += Kc[i][j]; }
  return s / (kNorm * yNorm);
}
function rbfTreeCorr(K, T, perm, mask) {   // Pearson over i<j (optionally where mask[i][j]) of K_ij and -T_{perm i, perm j}
  var n = K.length, sx = 0, sy = 0, sxx = 0, syy = 0, sxy = 0, m = 0;
  for (var i = 0; i < n; i++) for (var j = i + 1; j < n; j++) { if (mask && !mask[i][j]) continue; var x = K[i][j], y = -T[perm[i]][perm[j]]; sx += x; sy += y; sxx += x * x; syy += y * y; sxy += x * y; m++; }
  var cov = sxy / m - sx * sy / (m * m), vx = sxx / m - sx * sx / (m * m), vy = syy / m - sy * sy / (m * m);
  return cov / Math.sqrt(vx * vy);
}
function rbfEffectiveDim(K) { var n = K.length, e = rbfJacobi(K.map(function (r) { return r.map(function (x) { return x / n; }); })), lam = 1 / n, d = 0; e.values.forEach(function (mu) { if (mu > 0) d += mu / (mu + lam); }); return d; }

function rbfSummary(obs, draws) {
  var B = draws.length, mean = draws.reduce(function (a, b) { return a + b; }, 0) / B;
  var v = draws.reduce(function (a, b) { return a + (b - mean) * (b - mean); }, 0) / (B - 1), sd = Math.sqrt(v);
  var z = sd > 1e-15 ? (obs - mean) / sd : null, ge = draws.filter(function (d) { return d >= obs; }).length;
  return { observed: obs, mean: mean, sd: sd, z: z, dBc: z !== null && z !== 0 ? 20 * Math.log10(Math.abs(z)) : null, p_upper: (1 + ge) / (1 + B) };
}

// opts: {G, ref:bool[], levels:{name: labels[]}, nested:{child: parent}, tree: n x n or null, perms, seed, ks}
function rbfMeasureField(opts) {
  var G = opts.G, ref = opts.ref, n = G.length, ks = opts.ks || [-4, -3, -2, -1, 0, 1, 2, 3, 4];
  var B = opts.perms || 999, seed = opts.seed === undefined ? 20261130 : opts.seed;
  var F = []; for (var i = 0; i < n; i++) if (!ref[i]) F.push(i);
  var nf = F.length, levelNames = Object.keys(opts.levels);
  var built = rbfCharts(G, ref);
  var rand = rbfMulberry32(seed), perms = [F.map(function (_, i) { return i; })];
  for (var b = 0; b < B; b++) perms.push(rbfPermutation(nf, rand));
  // conditional nulls: a nested level is permuted only within its parent's groups
  var nested = opts.nested || {}, within = {};
  Object.keys(nested).forEach(function (child, t) {
    var parent = nested[child], groups = {}, keys;
    F.forEach(function (row, i) { var g = String(opts.levels[parent][row]); (groups[g] = groups[g] || []).push(i); });
    keys = Object.keys(groups).sort();
    var r2 = rbfMulberry32(seed + 1 + t), list = [perms[0]];
    for (var b = 0; b < B; b++) { var p = perms[0].slice(); keys.forEach(function (g) { var m = groups[g], q = rbfPermutation(m.length, r2); m.forEach(function (pos, u) { p[pos] = m[q[u]]; }); }); list.push(p); }
    within[child] = { parent: parent, perms: list };
  });
  var labels = {}, yNorm = {};
  levelNames.forEach(function (L) { labels[L] = F.map(function (i) { return opts.levels[L][i]; }); yNorm[L] = rbfLabelNorm(labels[L]); });
  var T = opts.tree ? F.map(function (i) { return F.map(function (j) { return opts.tree[i][j]; }); }) : null;
  var cells = [], drawsBy = {};
  Object.keys(built.charts).forEach(function (name) {
    var ch = built.charts[name];
    ks.forEach(function (k) {
      var gamma = ch.gammaMed * Math.pow(2, k), K = [];
      for (var a = 0; a < nf; a++) { K.push(new Array(nf)); for (var c = 0; c < nf; c++) K[a][c] = Math.exp(-gamma * ch.D2[F[a]][F[c]]); }
      var Kc = rbfCenter(K), kn = 0; for (a = 0; a < nf; a++) for (c = 0; c < nf; c++) kn += Kc[a][c] * Kc[a][c]; kn = Math.sqrt(kn);
      var cell = { chart: name, k: k, gamma: gamma, deff: rbfEffectiveDim(K), stats: {} };
      levelNames.forEach(function (L) {
        var d = perms.map(function (p) { return rbfAlignment(Kc, kn, labels[L], yNorm[L], p); });
        cell.stats["align:" + L] = rbfSummary(d[0], d.slice(1));
        (drawsBy["align:" + L] = drawsBy["align:" + L] || []).push(d);
        if (within[L]) {
          var key = "align:" + L + "|" + within[L].parent, dw = within[L].perms.map(function (p) { return rbfAlignment(Kc, kn, labels[L], yNorm[L], p); });
          cell.stats[key] = rbfSummary(dw[0], dw.slice(1)); (drawsBy[key] = drawsBy[key] || []).push(dw);
        }
      });
      if (T) {
        var d = perms.map(function (p) { return rbfTreeCorr(K, T, p, null); }); cell.stats.tree = rbfSummary(d[0], d.slice(1)); (drawsBy.tree = drawsBy.tree || []).push(d);
        Object.keys(within).forEach(function (child) {
          var par = labels[within[child].parent], mask = par.map(function (a) { return par.map(function (b) { return a === b; }); });
          var key = "tree|" + within[child].parent, dt = within[child].perms.map(function (p) { return rbfTreeCorr(K, T, p, mask); });
          cell.stats[key] = rbfSummary(dt[0], dt.slice(1)); (drawsBy[key] = drawsBy[key] || []).push(dt);
        });
      }
      cells.push(cell);
    });
  });
  // max-standardized adjustment over every (chart, gamma) cell, per statistic
  var adjusted = {};
  Object.keys(drawsBy).forEach(function (stat) {
    var rows = drawsBy[stat].map(function (d) { var s = rbfSummary(d[0], d.slice(1)); return d.map(function (x) { return s.sd > 1e-15 ? (x - s.mean) / s.sd : 0; }); });
    var maxNull = []; for (var b = 1; b <= B; b++) { var m = -Infinity; rows.forEach(function (r) { if (r[b] > m) m = r[b]; }); maxNull.push(m); }
    adjusted[stat] = rows.map(function (r) { var ge = maxNull.filter(function (m) { return m >= r[0]; }).length; return (1 + ge) / (1 + B); });
  });
  var idx = {}; Object.keys(adjusted).forEach(function (s) { idx[s] = 0; });
  cells.forEach(function (cell) { Object.keys(cell.stats).forEach(function (s) { cell.stats[s].p_adjusted = adjusted[s][idx[s]++]; }); });
  // resolution scale per statistic and chart: the gamma multiplier with the largest z
  var peaks = {};
  Object.keys(built.charts).forEach(function (name) {
    peaks[name] = {};
    Object.keys(drawsBy).forEach(function (stat) {
      var best = null; cells.forEach(function (c) { if (c.chart === name && c.stats[stat].z !== null && (!best || c.stats[stat].z > best.stats[stat].z)) best = c; });
      peaks[name][stat] = best ? { k: best.k, gamma: best.gamma, z: best.stats[stat].z } : null;
    });
  });
  return {
    version: RBF_FIELD_VERSION, n: n, n_field: nf, permutations: B, seed: seed, lens_power: built.power,
    reference_pca_explained: built.explained,
    gamma_med: Object.keys(built.charts).reduce(function (o, k) { o[k] = built.charts[k].gammaMed; return o; }, {}),
    cells: cells, peaks: peaks
  };
}

// Mean kernel affinity of named pairs against a label-shuffle null (all rows).
function rbfPairTest(D2, gamma, pairs, groupOf, B, seed) {
  var n = D2.length, rand = rbfMulberry32(seed);
  function stat(perm) { var s = 0; pairs.forEach(function (p) { s += Math.exp(-gamma * D2[perm[p[0]]][perm[p[1]]]); }); return s / pairs.length; }
  // null: permute rows within the same group (e.g. kind C/P), keeping pair structure
  var groups = {}; for (var i = 0; i < n; i++) (groups[groupOf[i]] = groups[groupOf[i]] || []).push(i);
  var id = []; for (i = 0; i < n; i++) id.push(i);
  var draws = [];
  for (var b = 0; b < B; b++) {
    var perm = id.slice();
    Object.keys(groups).forEach(function (g) { var m = groups[g], q = rbfPermutation(m.length, rand); m.forEach(function (row, t) { perm[row] = m[q[t]]; }); });
    draws.push(stat(perm));
  }
  return rbfSummary(stat(id), draws);
}

if (typeof module !== "undefined") module.exports = { rbfMeasureField: rbfMeasureField, rbfCharts: rbfCharts, rbfLens: rbfLens, rbfPcaFrame: rbfPcaFrame, rbfPairTest: rbfPairTest, rbfJacobi: rbfJacobi, rbfMulberry32: rbfMulberry32, rbfPermutation: rbfPermutation, RBF_FIELD_VERSION: RBF_FIELD_VERSION };
