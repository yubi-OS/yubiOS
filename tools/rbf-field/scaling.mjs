// Exploratory, label-free sensitivity screen. No graph is selected for an ontology claim.
import { dot, jacobi, lens, mulberry32, unit } from "./core.mjs";
import { bfs, largestComponent } from "./graphdim.mjs";

export function rankedNeighbours(A) {
  return A.map((a, i) => A.map((b, j) => [j, j === i ? -Infinity : dot(a, b)])
    .sort((x, y) => y[1] - x[1] || x[0] - y[0]).slice(0, -1).map(([j]) => j));
}

export function graphFromRanks(ranks, k, linkage) {
  const nearest = ranks.map((r) => new Set(r.slice(0, k)));
  const out = ranks.map(() => new Set());
  nearest.forEach((ns, i) => {
    for (const j of ns) if (linkage === "union" || nearest[j].has(i)) { out[i].add(j); out[j].add(i); }
  });
  return out.map((s) => [...s].sort((a, b) => a - b));
}

function scalingFit(series, name) {
  const n = series.length;
  const span = n ? series[n - 1][0] / series[0][0] : null;
  const base = { window: series, span };
  if (n < 4 || span < 4) return { ...base, status: "insufficient_window" };
  const points = series.map(([x, y]) => [Math.log(x), Math.log(y)]);
  const mx = points.reduce((s, p) => s + p[0], 0) / n, my = points.reduce((s, p) => s + p[1], 0) / n;
  let xx = 0, yy = 0, xy = 0;
  for (const [x, y] of points) { xx += (x - mx) ** 2; yy += (y - my) ** 2; xy += (x - mx) * (y - my); }
  if (!(xx > 0 && yy > 0)) return { ...base, status: "degenerate_fit" };
  const signed = xy / xx, slope = name === "spectral" ? -signed : signed, r2 = xy ** 2 / (xx * yy);
  if (!(slope > 0) || !Number.isFinite(r2) || r2 < 0.98) return { ...base, slope, r2, status: "poor_fit" };
  return { ...base, slope, r2, exponent: name === "walk" ? 2 / slope : name === "spectral" ? 2 * slope : slope, status: "fit" };
}

// Compute exact component diameter and mean ball growth over all starts.
export function scalingWindows(adj, seed = 20261130, continuous = false) {
  const n = adj.length;
  if (n < 2) return { diameter: 0, status: "no_component", mass: null, walk: null };
  const dist = adj.map((_, s) => bfs(adj, s));
  if (dist.some((d) => d.some((v) => v < 0))) throw new RangeError("scalingWindows requires connected graph");
  const diameter = dist.reduce((m, d) => Math.max(m, ...d), 0);
  const degreeSum = adj.reduce((sum, a) => sum + a.length, 0);
  // Stationary MSD from a uniform start and a degree-weighted destination.
  const stationaryMsd = dist.reduce((sum, d) => sum + d.reduce((acc, v, i) => acc + v * v * adj[i].length, 0), 0) / (n * degreeSum);
  const hist = Array(diameter + 1).fill(0);
  for (const row of dist) for (const v of row) hist[v]++;
  const meanBall = [];
  for (let r = 0, sum = 0; r <= diameter; r++) { sum += hist[r]; meanBall.push(sum / n); }
  const mass = meanBall.flatMap((v, r) => r >= 2 && v < n / 2 ? [[r, v]] : []);
  // Four walks per vertex with a label-independent, fixed seed. Never search for a best sub-window.
  // Stop the prefix before RMS reaches half the exact diameter or the observed MSD stops growing.
  const rnd = mulberry32(seed), times = [2, 3, 4, 6, 9, 13, 20, 30, 45, 68];
  const msd = Array(times.length).fill(0);
  for (let start = 0; start < n; start++) for (let replicate = 0; replicate < 4; replicate++) {
    let v = start, t = 0;
    let next = continuous ? -Math.log1p(-rnd()) : 0;
    times.forEach((T, j) => {
      if (continuous) {
        while (next <= T) { v = adj[v][Math.floor(rnd() * adj[v].length)]; next -= Math.log1p(-rnd()); }
      } else {
        for (; t < T; t++) v = adj[v][Math.floor(rnd() * adj[v].length)];
      }
      msd[j] += dist[start][v] ** 2;
    });
  }
  const walkCurve = times.map((t, i) => [t, msd[i] / (4 * n)]);
  const walk = [];
  for (const [t, v] of walkCurve) {
    if (!(v > 0) || Math.sqrt(v) >= diameter / 2 || (walk.length && v <= walk.at(-1)[1])) break;
    walk.push([t, v]);
  }
  return { diameter, stationary_msd: stationaryMsd, mean_ball: meanBall, walk_curve: walkCurve, mass: scalingFit(mass, "mass"), walk: scalingFit(walk, "walk") };
}

// Exploratory follow-up for configurations that passed the discrete screen. The symmetric
// normalized Laplacian is similar to I - D^{-1}A (the continuous-time rate-one walk generator).
export function spectralFollowup(adj, seed) {
  const continuous = scalingWindows(adj, seed, true);
  if (continuous.walk.status !== "fit") return { continuous_walk: continuous.walk, status: "insufficient_continuous_walk" };
  const n = adj.length;
  const lap = adj.map((nb, i) => {
    const row = Array(n).fill(0);
    row[i] = 1;
    for (const j of nb) row[j] = -1 / Math.sqrt(nb.length * adj[j].length);
    return row;
  });
  const { values, residual } = jacobi(lap);
  const base = { continuous_walk: continuous.walk, stationary_msd: continuous.stationary_msd, eigen_residual: residual };
  if (!Number.isFinite(residual) || residual > 1e-8 || values.some((v) => !Number.isFinite(v) || v < -1e-8 || v > 2 + 1e-8)) return { ...base, status: "unreliable_spectrum" };
  const heat = continuous.walk.window.map(([t]) => [t, values.reduce((sum, e) => sum + Math.exp(-t * Math.max(0, e)), 0) / n]);
  const spectral = scalingFit(heat.filter(([, p]) => p > 4 / n), "spectral");
  if (spectral.status !== "fit" || spectral.window.length !== heat.length) return { ...base, spectral, status: "insufficient_matched_spectral_fit" };
  const prediction = 2 * continuous.mass.exponent / continuous.walk.exponent;
  const delta = spectral.exponent - prediction;
  return { ...base, spectral, prediction, delta, status: Math.abs(delta) <= 0.1 ? "exploratory_consistent" : "exploratory_inconsistent" };
}

export function analyzeScaling(spec) {
  const seed = 20261130, X = spec.X.map(unit), ref = spec.ref;
  const Y = lens(X, ref).Y;
  const rows = [];
  for (const [chart, A] of [["native", X], ["lensed", Y]]) {
    const ranks = rankedNeighbours(ref.map((r) => A[r]));
    for (const linkage of ["union", "mutual"]) for (const k of [2, 4, 8, 16]) {
      const g = largestComponent(graphFromRanks(ranks, k, linkage));
      const coverage = g.nodes.length / ref.length;
      const base = { chart, linkage, k, component: g.nodes.length, coverage };
      if (coverage < 0.9) {
        rows.push({ ...base, status: "insufficient_coverage" });
        continue;
      }
      const out = scalingWindows(g.adj, seed);
      const eligible = out.mass.status === "fit" && out.walk.status === "fit";
      rows.push({ ...base, ...out, status: eligible ? "eligible_for_spectral_followup" : "insufficient_scaling",
        ...(eligible ? { spectral_followup: spectralFollowup(g.adj, seed) } : {}) });
    }
  }
  return { references: ref.length, seed, rows };
}
