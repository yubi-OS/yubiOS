// Held-out placement (papers/data/rbf-field/PLACEMENT-PROTOCOL.md): can field items be placed
// under their true ontology ancestors using only reference labels and the embedding geometry?
// Pure and dependency-free, like core.mjs, and pasted with it into the Cloudflare sandbox.

import { dot, lens, median, mulberry32, pairValues, rbf, shuffleIn, sqdist, unit } from "./core.mjs";

// The six frozen scorers. Each maps (q, member references) to a class score; all but the last are
// Paper V's equal-prior class score, the mean kernel to the members.
export function placementScorers(X, ref) {
  const L = lens(X, ref);
  const D2n = sqdist(X), D2p = sqdist(L.Y);
  const gn = 1 / (2 * median(pairValues(D2n, ref))), gp = 1 / (2 * median(pairValues(D2p, ref)));
  const G = X.map((a) => X.map((b) => dot(a, b)));
  const kernels = {
    "cosine": G,
    "rbf x1": rbf(D2n, gn),
    "rbf x4": rbf(D2n, 4 * gn),
    "rbf Paper V tau=0.05": rbf(D2n, 10),
    "lensed rbf x4": rbf(D2p, 4 * gp),
  };
  const scorers = {};
  for (const [name, K] of Object.entries(kernels)) {
    scorers[name] = (q, mem) => { let s = 0; for (const r of mem) s += K[q][r]; return s / mem.length; };
  }
  // The centroid norm depends only on the member set, so it is computed once per set.
  const norms = new WeakMap();
  scorers["centroid cosine"] = (q, mem) => {
    if (!norms.has(mem)) { let w = 0; for (const r of mem) for (const t of mem) w += G[r][t]; norms.set(mem, Math.sqrt(w) / mem.length); }
    let s = 0;
    for (const r of mem) s += G[q][r];
    return s / mem.length / norms.get(mem);
  };
  return { scorers, kernels, lens_power: L.s, lens_norm_error: L.normError, median_gamma: { native: gn, powered: gp } };
}

// Primary endpoint: placement at level L given the item's true level-(L-1) ancestor.
// Null: the references' level-L labels are permuted within each level-(L-1) parent.
export function levelPlacement(scorers, paths, ref, field, L, B, seed) {
  const names = Object.keys(scorers), fs = Object.values(scorers);
  const pkey = (p) => p.slice(0, L).join(">");
  const refs = ref.filter((r) => paths[r].length > L);
  const items = field.filter((q) => paths[q].length > L + 1);
  const evaluate = (childOf) => {
    const byParent = new Map();
    for (const r of refs) {
      const pk = pkey(paths[r]);
      if (!byParent.has(pk)) byParent.set(pk, new Map());
      const m = byParent.get(pk), c = childOf.get(r);
      if (!m.has(c)) m.set(c, []);
      m.get(c).push(r);
    }
    const correct = new Array(fs.length).fill(0);
    let scored = 0, unreachable = 0, single = 0, chance = 0;
    for (const q of items) {
      const cand = byParent.get(pkey(paths[q])), truth = paths[q][L];
      if (!cand || !cand.has(truth)) { unreachable++; continue; }
      if (cand.size < 2) { single++; continue; }
      scored++; chance += 1 / cand.size;
      fs.forEach((f, k) => {
        let best = -Infinity, arg = null;
        for (const [c, mem] of cand) { const v = f(q, mem); if (v > best) { best = v; arg = c; } }
        if (arg === truth) correct[k]++;
      });
    }
    return { scored, unreachable, single, chance, correct };
  };
  const obs = evaluate(new Map(refs.map((r) => [r, paths[r][L]])));
  const groups = new Map();
  for (const r of refs) { const pk = pkey(paths[r]); if (!groups.has(pk)) groups.set(pk, []); groups.get(pk).push(r); }
  const rnd = mulberry32(seed), draws = [];
  for (let b = 0; b < B; b++) {
    const childOf = new Map();
    for (const g of groups.values()) { const lab = shuffleIn(g.map((r) => paths[r][L]), rnd); g.forEach((r, t) => childOf.set(r, lab[t])); }
    draws.push(evaluate(childOf).correct);
  }
  const mean = names.map((_, k) => draws.reduce((s, d) => s + d[k], 0) / B);
  const sd = names.map((_, k) => Math.sqrt(draws.reduce((s, d) => s + (d[k] - mean[k]) ** 2, 0) / (B - 1)));
  const z = names.map((_, k) => (sd[k] > 0 ? (obs.correct[k] - mean[k]) / sd[k] : null));
  const maxima = draws.map((d) => Math.max(...d.map((v, k) => (sd[k] > 0 ? (v - mean[k]) / sd[k] : -Infinity))));
  return {
    level: L, eligible: items.length, scored: obs.scored, unreachable: obs.unreachable, single_candidate: obs.single,
    chance_correct: obs.chance,
    scorers: names.map((name, k) => ({
      scorer: name, correct: obs.correct[k], null_mean: mean[k], z: z[k],
      p: (1 + draws.filter((d) => d[k] >= obs.correct[k]).length) / (B + 1),
      p_max_adjusted: z[k] === null ? null : (1 + maxima.filter((m) => m >= z[k] - 1e-12).length) / (B + 1),
    })),
  };
}

// Secondary 1: greedy top-down path from Thing, choosing among the predicted node's children.
export function greedyPaths(scorers, paths, ref, field) {
  const children = new Map();
  for (const r of ref) {
    for (let L = 1; L < paths[r].length; L++) {
      const pk = paths[r].slice(0, L).join(">");
      if (!children.has(pk)) children.set(pk, new Map());
      const m = children.get(pk);
      if (!m.has(paths[r][L])) m.set(paths[r][L], []);
      m.get(paths[r][L]).push(r);
    }
  }
  const items = field.filter((q) => paths[q].length > 2);
  let chanceFull = 0;
  const chanceLevel1 = [];
  for (const q of items) {
    let pr = 1;
    for (let L = 1; L < paths[q].length - 1; L++) {
      const cand = children.get(paths[q].slice(0, L).join(">"));
      pr *= cand && cand.has(paths[q][L]) ? 1 / cand.size : 0;
      if (L === 1) chanceLevel1.push(pr);
    }
    chanceFull += pr;
  }
  const out = { depth_input: "true ancestor depth", items: items.length, chance_full_path: chanceFull, chance_root: chanceLevel1.reduce((a, b) => a + b, 0), scorers: {} };
  const predicted = {};
  for (const [name, f] of Object.entries(scorers)) {
    let levels = 0, right = 0, full = 0, root = 0;
    predicted[name] = [];
    for (const q of items) {
      const H = paths[q].length - 2;
      const pred = [paths[q][0]];
      for (let L = 1; L <= H; L++) {
        const cand = children.get(pred.join(">"));
        if (!cand) break;
        let best = -Infinity, arg = null;
        for (const [c, mem] of cand) { const v = f(q, mem); if (v > best) { best = v; arg = c; } }
        pred.push(arg);
      }
      let k = 0;
      while (k < H && pred[k + 1] === paths[q][k + 1]) k++;
      levels += H; right += k;
      if (k === H) full++;
      if (k >= 1) root++;
      predicted[name].push(pred.slice(1).join(">"));
    }
    out.scorers[name] = { fraction_of_ancestor_levels_correct: right / levels, full_path_correct: full, root_correct: root };
  }
  return { summary: out, predicted, items };
}

// Average-linkage tree on the references alone, as explicit nodes. Leaves are 0..n-1 (local).
export function upgmaTree(K, idx) {
  const n = idx.length;
  const S = idx.map((i) => Float64Array.from(idx, (j) => K[i][j]));
  const size = new Array(n).fill(1), alive = new Array(n).fill(true), node = idx.map((_, a) => a);
  const left = [], right = [], members = idx.map((_, a) => [a]);
  for (let step = 1; step < n; step++) {
    let best = -Infinity, A = -1, Bc = -1;
    for (let a = 0; a < n; a++) {
      if (!alive[a]) continue;
      const row = S[a];
      for (let b = a + 1; b < n; b++) if (alive[b] && row[b] > best) { best = row[b]; A = a; Bc = b; }
    }
    for (let c = 0; c < n; c++) {
      if (!alive[c] || c === A || c === Bc) continue;
      const v = (size[A] * S[A][c] + size[Bc] * S[Bc][c]) / (size[A] + size[Bc]);
      S[A][c] = S[c][A] = v;
    }
    const id = n + left.length;
    left.push(node[A]); right.push(node[Bc]); members.push(members[node[A]].concat(members[node[Bc]]));
    size[A] += size[Bc]; node[A] = id; alive[Bc] = false;
  }
  return { n, left, right, members, root: n + left.length - 1 };
}

// Secondary 2: place each field item by descending a label-free reference tree (higher mean
// kernel at each merge) and by flat nearest reference; score the LCA depth to the placed reference.
export function treePlacement(K, paths, ref, field, B, seed) {
  const tree = upgmaTree(K, ref);
  const lca = (p, q) => { let k = 0; while (k < p.length && k < q.length && p[k] === q[k]) k++; return k - 1; };
  const meanK = (q, mem) => { let s = 0; for (const a of mem) s += K[q][ref[a]]; return s / mem.length; };
  const descend = (q) => {
    let v = tree.root;
    while (v >= tree.n) {
      const l = tree.left[v - tree.n], r = tree.right[v - tree.n];
      v = meanK(q, tree.members[l]) >= meanK(q, tree.members[r]) ? l : r;
    }
    return ref[v];
  };
  const nearest = (q) => { let best = -Infinity, arg = -1; for (const r of ref) if (K[q][r] > best) { best = K[q][r]; arg = r; } return arg; };
  const score = (placed) => {
    let sum = 0, root = 0, parent = 0;
    field.forEach((q, a) => {
      const d = lca(paths[q], paths[placed[a]]);
      sum += d; if (d >= 1) root++; if (d >= paths[q].length - 2) parent++;
    });
    return { mean_lca_depth: sum / field.length, root_correct: root, under_true_parent: parent };
  };
  const result = {};
  const placedBy = {};
  for (const [name, f] of [["tree descent", descend], ["nearest reference", nearest]]) {
    const placed = field.map(f);
    placedBy[name] = placed;
    const obs = score(placed), rnd = mulberry32(seed), draws = [];
    for (let b = 0; b < B; b++) draws.push(score(shuffleIn(placed.slice(), rnd)));
    const stat = (key) => {
      const v = draws.map((d) => d[key]), mean = v.reduce((s, x) => s + x, 0) / B;
      const sd = Math.sqrt(v.reduce((s, x) => s + (x - mean) ** 2, 0) / (B - 1));
      return { observed: obs[key], null_mean: mean, z: sd > 0 ? (obs[key] - mean) / sd : null, p: (1 + v.filter((x) => x >= obs[key]).length) / (B + 1) };
    };
    result[name] = { mean_lca_depth: stat("mean_lca_depth"), root_correct: stat("root_correct"), under_true_parent: stat("under_true_parent") };
  }
  return { field: field.length, ...result, placedBy };
}

// The placement study: spec = { X, ref, paths, leak, names, B, seed }.
export function analyzePlacement(spec) {
  const seed = spec.seed || 20261130, B = spec.B || 199;
  const X = spec.X.map(unit), n = X.length, ref = spec.ref;
  const refSet = new Set(ref);
  const field = [...Array(n).keys()].filter((i) => !refSet.has(i));
  const clean = field.filter((i) => !spec.leak[i]);
  const S = placementScorers(X, ref);
  const Lmax = Math.max(...spec.paths.map((p) => p.length - 1));
  const run = (items) => {
    const levels = [];
    for (let L = 1; L < Lmax; L++) levels.push(levelPlacement(S.scorers, spec.paths, ref, items, L, B, seed + L));
    const greedy = greedyPaths(S.scorers, spec.paths, ref, items);
    const trees = {};
    let placed = null;
    for (const k of ["lensed rbf x4", "rbf x4", "cosine"]) {
      const t = treePlacement(S.kernels[k], spec.paths, ref, items, B, seed + 31);
      if (k === "lensed rbf x4") placed = t.placedBy["tree descent"];
      delete t.placedBy; trees[k] = t;
    }
    return { field_items: items.length, level_placement: levels, greedy_path: greedy.summary, reference_tree: trees, _greedy: greedy, _placed: placed };
  };
  const main = run(field), control = run(clean);
  const g = main._greedy, idxOf = new Map(g.items.map((q, a) => [q, a]));
  const tIdx = new Map(field.map((q, a) => [q, a]));
  const items = field.map((q) => [
    spec.names[q], spec.paths[q].join(">"), spec.leak[q] ? 1 : 0,
    idxOf.has(q) ? g.predicted["rbf x4"][idxOf.get(q)] : null,
    idxOf.has(q) ? g.predicted["centroid cosine"][idxOf.get(q)] : null,
    spec.names[main._placed[tIdx.get(q)]],
  ]);
  delete main._greedy; delete control._greedy; delete main._placed; delete control._placed;
  return {
    n, references: ref.length, field: field.length, control_field: clean.length,
    lens_power: S.lens_power, identities: { lens_unit_norm_max_error: S.lens_norm_error }, median_gamma: S.median_gamma,
    main, control_without_lexical_leak: control,
    items_columns: ["term", "true path", "definition names an ancestor", "greedy path, rbf x4", "greedy path, centroid cosine", "tree-descent placement, lensed rbf x4"],
    items,
  };
}
