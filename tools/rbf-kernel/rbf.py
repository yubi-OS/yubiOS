#!/usr/bin/env python3
"""rbf.py -- where an RBF kernel enters the five-paper data flow, as checks and measurements.

Subcommands
  --selftest            identities I1-I9 of papers/data/data-flow-rbf/RBF.md, each able to fail
  atom                  the single-action atom on the 2286 x 9 master matrix read three ways:
                        chordal distance (Lemma 1), kernel pole affinity, and MMD to the pole
  schema                the PR 340 Schema.org bank through the JS field core (field.mjs) and an
                        independent numpy route; asserts parity and writes results

numpy + scipy. Deterministic given the seeds recorded in the outputs.
"""

import argparse
import csv
import hashlib
import json
import subprocess
import sys
import zipfile
from pathlib import Path

import numpy as np
from scipy import special

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ZIP = ROOT / "papers/is-this-x-2026-08-12-Final.zip"
BANK = ROOT / "papers/data/ontology-field"
OUT = ROOT / "papers/data/data-flow-rbf"
SEED = 20261130


# ----------------------------------------------------------------------------- kernels

def rbf(X, Y, gamma):
    d2 = np.sum(X * X, 1)[:, None] + np.sum(Y * Y, 1)[None, :] - 2 * X @ Y.T
    return np.exp(-gamma * np.maximum(d2, 0))


def gibbs(Q, R, tau):
    """Paper V weight exp(-E/tau), E = 1 - q.r on the unit sphere."""
    return np.exp(-(1 - Q @ R.T) / tau)


def center(K):
    n = len(K)
    H = np.eye(n) - 1 / n
    return H @ K @ H


def alignment(K, labels):
    Y = (labels[:, None] == labels[None, :]).astype(float)
    Kc, Yc = center(K), center(Y)
    return float(np.sum(Kc * Yc) / (np.linalg.norm(Kc) * np.linalg.norm(Yc)))


def effective_dim(K):
    n = len(K)
    mu = np.linalg.eigvalsh(K / n)
    return float(np.sum(mu[mu > 0] / (mu[mu > 0] + 1 / n)))


def fibonacci(n):
    i = np.arange(n)
    z = 1 - (2 * i + 1) / n
    phi = 2 * np.pi * i / ((1 + 5 ** 0.5) / 2)
    r = np.sqrt(1 - z * z)
    return np.column_stack([r * np.cos(phi), r * np.sin(phi), z])


# ----------------------------------------------------------------------------- identities

def selftest():
    rng = np.random.default_rng(SEED)
    checks = []

    def check(name, ok, detail):
        checks.append((name, bool(ok), detail))

    # I1  on the unit sphere the Gaussian RBF is a von Mises-Fisher (zonal) kernel, and
    #     Paper V's Gibbs weight is the RBF with gamma = 1/(2 tau)
    X = rng.normal(size=(40, 1024)); X /= np.linalg.norm(X, axis=1, keepdims=True)
    g = 7.5
    vmf = np.exp(-2 * g) * np.exp(2 * g * X @ X.T)
    e1 = np.max(np.abs(rbf(X, X, g) - vmf))
    e1b = np.max(np.abs(gibbs(X, X, 0.05) - rbf(X, X, 1 / (2 * 0.05))))
    check("I1 RBF = vMF(kappa=2 gamma) = Gibbs(tau=1/(2 gamma)) on S^1023", e1 < 1e-12 and e1b < 1e-12, f"{e1:.1e}, {e1b:.1e}")

    # I2  Funk-Hecke on S^2: exp(kappa t) = sum (2l+1) i_l(kappa) P_l(t), so the RBF is diagonal in
    #     spherical harmonics with eigenvalue ratio i_l(kappa)/i_0(kappa)
    t = np.linspace(-1, 1, 201)
    kap = 12.0
    series = sum((2 * l + 1) * special.spherical_in(l, kap) * special.eval_legendre(l, t) for l in range(80))
    e2 = np.max(np.abs(series - np.exp(kap * t))) / np.exp(kap)
    check("I2 Funk-Hecke expansion of exp(kappa t) on S^2", e2 < 1e-12, f"abs/e^kappa {e2:.1e}")

    # I3  RBF -> heat kernel: on S^(d-1), I_{l+d/2-1}(kappa)/I_{d/2-1}(kappa) -> exp(-l(l+d-2)/(2 kappa)),
    #     i.e. RBF(gamma) ~ heat at t = 1/(4 gamma), once kappa >> l^2 and kappa >> d^2.
    #     The large-kappa error falls like 1/kappa; in 1024-D at moderate kappa the map fails.
    def ratio(l, d, kappa):
        nu = d / 2 - 1
        return float(np.prod([bessel_ratio(nu + q, kappa) for q in range(l)]))
    errs = []
    for kappa in (50.0, 500.0, 5000.0):
        errs.append(max(abs(np.log(ratio(l, 3, kappa)) + l * (l + 1) / (2 * kappa)) for l in (1, 2, 3)))
    hi = {k: float(ratio(1, 1024, k)) for k in (20.0, 2e4, 2e7)}
    ok3 = errs[0] > errs[1] > errs[2] and errs[2] < 1e-5 and abs(np.log(hi[2e7]) + 1023 / (2 * 2e7)) < 1e-6 and hi[20.0] < 0.05
    check("I3 RBF eigen-ratios -> exp(-l(l+d-2)/(2 kappa)) (S^2: kappa>>l^2; S^1023: only kappa>>d^2)", ok3,
          f"S^2 log-err {errs[0]:.1e}>{errs[1]:.1e}>{errs[2]:.1e}; S^1023 l=1 ratio at kappa 20/2e4/2e7 = {hi[20.0]:.4f}/{hi[2e4]:.4f}/{hi[2e7]:.6f}")

    # I4  Hamming cube: on {0,1}^d the RBF is r^{|x xor y|}, r = e^-gamma; its Walsh eigenvalue
    #     ratio at degree j is tanh(gamma/2)^j, the heat kernel of H(d,2) at t = -log(tanh(gamma/2))/2
    d = 6
    cube = np.array([[(i >> b) & 1 for b in range(d)] for i in range(2 ** d)], float)
    gam = 0.9
    K = rbf(cube, cube, gam)
    H = np.array([[(-1) ** bin(i & j).count("1") for j in range(2 ** d)] for i in range(2 ** d)], float)
    lam = np.diag(H @ K @ H) / 2 ** d
    deg = np.array([bin(i).count("1") for i in range(2 ** d)])
    e4 = np.max(np.abs(lam / lam[0] - np.tanh(gam / 2) ** deg))
    off = np.max(np.abs(H @ K @ H / 2 ** d - np.diag(lam)))
    check("I4 cube RBF: Walsh-diagonal, ratio tanh(gamma/2)^|S|", e4 < 1e-12 and off < 1e-9, f"{e4:.1e}, off-diag {off:.1e}")

    # I5  Paper I's Fourier design is a random-Fourier-feature map: frequencies f ~ N(0, s^2)
    #     give E[phi(t).phi(t')] = exp(-2 pi^2 s^2 (t-t')^2); error ~ 1/sqrt(k)
    s = 3.0
    tt = np.linspace(0, 1, 50)
    target = np.exp(-2 * np.pi ** 2 * s ** 2 * (tt[:, None] - tt[None, :]) ** 2)
    errs5 = []
    for k in (64, 4096):
        f = rng.normal(0, s, k)
        Phi = np.hstack([np.sin(2 * np.pi * np.outer(tt, f)), np.cos(2 * np.pi * np.outer(tt, f))]) / np.sqrt(k)
        errs5.append(np.max(np.abs(Phi @ Phi.T - target)))
    check("I5 Paper I flat-curve design = RFF of an RBF in t", errs5[1] < errs5[0] and errs5[1] < 0.06, f"k=64 {errs5[0]:.3f}, k=4096 {errs5[1]:.3f}")

    # I6  atom: for any strictly decreasing g, argmin chordal distance = argmax g(distance);
    #     the kernel atom delta k(p',p*) - k(p,p*) has the sign of the chordal delta
    P = rng.normal(size=(500, 9, 3)); P /= np.linalg.norm(P, axis=2, keepdims=True)
    pole = np.array([0, 0, 1.0])
    dpost = np.linalg.norm(P - pole, axis=2)
    agree = all(np.array_equal(np.argmin(dpost, 1), np.argmax(np.exp(-gg * dpost ** 2), 1)) for gg in (0.1, 1, 10, 100))
    check("I6 kernel atom selects the chordal atom at every gamma", agree, "500 synthetic files x 9 candidates x 4 gammas")

    # I7  one-point MMD update in closed form equals recomputation; I8 simultaneous moves add up
    #     to the singles plus 2/N^2 sum_{i<j} <delta_i, delta_j>
    Z = fibonacci(64)
    tgt = np.array([[0, 0, 1.0]])
    gam = 2.0

    def mmd2(A):
        return rbf(A, A, gam).mean() - 2 * rbf(A, tgt, gam).mean() + 1

    moves = {3: Z[10], 17: Z[40], 30: Z[31]}
    singles, deltas = {}, {}
    for i, new in moves.items():
        A = Z.copy(); A[i] = new
        singles[i] = mmd2(Z) - mmd2(A)
        deltas[i] = single_mmd_delta(Z, i, new, tgt[0], gam)
    e7 = max(abs(singles[i] - deltas[i]) for i in moves)
    A = Z.copy()
    for i, new in moves.items():
        A[i] = new
    joint = mmd2(Z) - mmd2(A)
    inter = 0.0
    keys = list(moves)
    for a in range(len(keys)):
        for b in range(a + 1, len(keys)):
            i, j = keys[a], keys[b]
            di = (Z[i], moves[i]); dj = (Z[j], moves[j])
            ip = (k1(di[1], dj[1], gam) - k1(di[1], dj[0], gam) - k1(di[0], dj[1], gam) + k1(di[0], dj[0], gam))
            inter += 2 * ip / len(Z) ** 2
    e8 = abs(joint - (sum(singles.values()) - inter))
    check("I7 closed-form one-point MMD delta", e7 < 1e-12, f"{e7:.1e}")
    check("I8 MMD composition = sum of atoms - 2/N^2 sum <delta_i,delta_j>", e8 < 1e-12, f"{e8:.1e}; interaction {inter:.2e}")

    # I9  centered alignment of the RBF tends to the linear-kernel alignment as gamma -> 0
    #     (PR 340's squared-distance gap is the linear limit), and D_eff runs 1 -> n/2
    Xs = rng.normal(size=(30, 5)); Xs /= np.linalg.norm(Xs, axis=1, keepdims=True)
    lab = np.repeat(np.arange(5), 6)
    lin = alignment(Xs @ Xs.T, lab)
    small = alignment(rbf(Xs, Xs, 1e-6), lab)
    d_lo, d_hi = effective_dim(rbf(Xs, Xs, 1e-8)), effective_dim(rbf(Xs, Xs, 1e8))
    check("I9 RBF alignment -> linear alignment as gamma -> 0; D_eff 1 -> n/2", abs(lin - small) < 1e-5 and abs(d_lo - 30 / 31) < 1e-3 and abs(d_hi - 15) < 1e-6,
          f"{lin:.6f} vs {small:.6f}; D_eff {d_lo:.4f} .. {d_hi:.4f}")

    width = max(len(c[0]) for c in checks)
    for name, ok, detail in checks:
        print(f"{'PASS' if ok else 'FAIL'}  {name:<{width}}  {detail}")
    if not all(c[1] for c in checks):
        print("RBF_SELFTEST_FAIL"); return 1
    print("RBF_SELFTEST_OK"); return 0


def bessel_ratio(nu, x, terms=4000):
    """I_{nu+1}(x) / I_nu(x): scaled Bessel values where they are representable, otherwise the
    Gauss continued fraction evaluated from the tail (converges once terms >> x; used when x is small)."""
    a, b = special.ive(nu + 1, x), special.ive(nu, x)
    if a > 1e-280 and b > 1e-280:
        return float(a / b)
    f = 0.0
    for m in range(terms, 0, -1):
        f = 1.0 / (2 * (nu + m) / x + f)
    return f


def k1(a, b, gamma):
    return float(np.exp(-gamma * np.sum((a - b) ** 2)))


def single_mmd_delta(P, i, new, pole, gamma):
    """MMD^2(P, delta_pole) before minus after moving row i to `new` (closed form, O(N))."""
    N = len(P)
    x = P[i]
    others = np.delete(P, i, axis=0)
    cross = (np.exp(-gamma * np.sum((others - new) ** 2, 1)) - np.exp(-gamma * np.sum((others - x) ** 2, 1))).sum()
    pole_gain = k1(new, pole, gamma) - k1(x, pole, gamma)
    return 2 / N * pole_gain - 2 / N ** 2 * cross


# ----------------------------------------------------------------------------- atom on the master matrix

def load_master():
    with zipfile.ZipFile(ZIP) as z:
        j = json.loads(z.read("is-this-x-2026-08-12/data/real/per_row_coverage_v3.json"))
    return np.array([r["covered"] for r in j["rows"]], dtype=float)


def frozen_frame(M):
    """rsi-descent's frame (z-score, PCA top-2, canonical sign) fitted once on M + all-ones row, then frozen."""
    sys.path.insert(0, str(ROOT / "tools/rsi-descent"))
    from rsi_descent import pca_frame, anchored, stereographic_lift
    sc, V, mu, sd = pca_frame(anchored(M.astype(np.int8)))
    zc_mean = ((anchored(M.astype(np.int8)) - mu) / sd).mean(0)

    def place(rows):
        Z = (np.asarray(rows, float) - mu) / sd - zc_mean
        uv = Z @ V
        return np.array([stereographic_lift(u, v) for u, v in uv])
    np.testing.assert_allclose(place(np.vstack([M, np.ones(M.shape[1])])), np.array([stereographic_lift(u, v) for u, v in sc]), atol=1e-12)
    return place


def atom(gammas=(0.25, 1.0, 4.0, 16.0), seed=SEED):
    M = load_master()
    place = frozen_frame(M)
    P = place(M)
    pole = place(np.ones((1, M.shape[1])))[0]
    N = len(M)
    rng = np.random.default_rng(seed)
    incomplete = [i for i in range(N) if M[i].sum() < M.shape[1]]
    chosen, randoms, d_pre, d_post, d_rand = {}, {}, [], [], []
    for i in incomplete:
        miss = np.flatnonzero(M[i] == 0)
        cand = np.repeat(M[i][None], len(miss), 0); cand[np.arange(len(miss)), miss] = 1
        Q = place(cand)
        d = np.linalg.norm(Q - pole, axis=1)
        j = int(np.argmin(d)); r = int(rng.integers(len(miss)))
        pre = np.linalg.norm(P[i] - pole)
        # Lemma 1 needs the null action among the candidates: if no flip moves toward the
        # pole in the frozen frame, the atom is a skip (rsi-descent applies a flip only if Delta > eps)
        if d[j] >= pre:
            chosen[i], post = P[i], pre
        else:
            chosen[i], post = Q[j], d[j]
        randoms[i] = Q[r]
        d_pre.append(pre); d_post.append(post); d_rand.append(d[r])
    d_pre, d_post, d_rand = map(np.array, (d_pre, d_post, d_rand))
    chordal = d_pre - d_post
    out = dict(rows=N, incomplete=len(incomplete), distinct_rows=int(len(np.unique(M, axis=0))), seed=seed,
               chordal=dict(mean=float(chordal.mean()), negative=int(np.sum(chordal < 0)), skips=int(np.sum(chordal == 0)),
                            random_flip_mean=float((d_pre - d_rand).mean()), random_flip_negative=int(np.sum(d_pre - d_rand < 0))),
               gammas={})
    for g in gammas:
        dk = np.exp(-g * d_post ** 2) - np.exp(-g * d_pre ** 2)
        dk_r = np.exp(-g * d_rand ** 2) - np.exp(-g * d_pre ** 2)
        sign_agree = int(np.sum(np.sign(dk) == np.sign(chordal)))
        underflow = int(np.sum((dk == 0) & (chordal != 0)))
        # MMD to the pole, every incomplete row's atom read against the whole corpus
        mmd, mmd_r, length = [], [], []
        for t, i in enumerate(incomplete):
            mmd.append(single_mmd_delta(P, i, chosen[i], pole, g))
            mmd_r.append(single_mmd_delta(P, i, randoms[i], pole, g))
            length.append(np.sqrt(max(0.0, 2 - 2 * k1(P[i], chosen[i], g))) / N)
        mmd, mmd_r = np.array(mmd), np.array(mmd_r)
        pole_part = 2 / N * dk
        crowd = pole_part - mmd
        # one cycle applied jointly: exact recomputation vs sum of singles
        A = P.copy()
        for i in incomplete:
            A[i] = chosen[i]
        joint = mmd2_pole(P, pole, g) - mmd2_pole(A, pole, g)
        rank = spearman(chordal, mmd)
        diff = mmd - mmd_r
        out["gammas"][str(g)] = dict(
            kernel_delta_mean=float(dk.mean()), kernel_delta_negative=int(np.sum(dk < 0)), sign_agreement=f"{sign_agree}/{len(chordal)}", kernel_underflow=underflow,
            kernel_vs_random_z=float((dk - dk_r).mean() / ((dk - dk_r).std(ddof=1) / np.sqrt(len(dk)))),
            mmd_delta_mean=float(mmd.mean()), mmd_delta_negative=int(np.sum(mmd < 0)), mmd_negative_while_chordal_positive=int(np.sum((mmd < 0) & (chordal > 1e-12))),
            pole_term_mean=float(pole_part.mean()), crowding_term_mean=float(crowd.mean()),
            mmd_vs_random_paired_z=float(diff.mean() / (diff.std(ddof=1) / np.sqrt(len(diff)))),
            spearman_chordal_vs_mmd=rank, rkhs_move_length_mean=float(np.mean(length)),
            cycle_joint=float(joint), cycle_sum_of_atoms=float(mmd.sum()), cycle_interaction=float(mmd.sum() - joint),
        )
    return out


def mmd2_pole(A, pole, g):
    sq = np.sum(A * A, 1)
    K = np.exp(-g * np.maximum(sq[:, None] + sq[None, :] - 2 * A @ A.T, 0))
    return float(K.mean() - 2 * np.exp(-g * np.sum((A - pole) ** 2, 1)).mean() + 1)


def spearman(a, b):
    from scipy.stats import spearmanr
    return float(spearmanr(a, b).statistic)


# ----------------------------------------------------------------------------- schema bank

def tree_distance(terms, source):
    """Shortest path through a common ancestor in the pinned Schema.org type graph."""
    with open(source, newline="", encoding="utf8") as f:
        rows = {r["id"].split("/")[-1]: r for r in csv.DictReader(f)}

    def up(t):
        dist, frontier = {t: 0}, [t]
        while frontier:
            nxt = []
            for u in frontier:
                for p in (x.split("/")[-1] for x in rows[u]["subTypeOf"].split(", ") if x):
                    if p in rows and p not in dist:
                        dist[p] = dist[u] + 1; nxt.append(p)
            frontier = nxt
        return dist
    ups = [up(t) for t in terms]
    n = len(terms)
    T = np.zeros((n, n))
    for i in range(n):
        for j in range(n):
            common = set(ups[i]) & set(ups[j])
            T[i, j] = min(ups[i][a] + ups[j][a] for a in common)
    return T


def subfamily(terms, families, source):
    with open(source, newline="", encoding="utf8") as f:
        rows = {r["id"].split("/")[-1]: r for r in csv.DictReader(f)}

    def paths(t):
        ps = [x.split("/")[-1] for x in rows[t]["subTypeOf"].split(", ") if x]
        return [[t]] if not ps else [p + [t] for q in ps if q in rows for p in paths(q)]
    out = []
    for t, fam in zip(terms, families):
        p = min((p for p in paths(t) if fam in p), key=len)
        i = p.index(fam)
        out.append(fam + "/" + (p[i + 1] if i + 1 < len(p) else t))
    return out


def within_perms(base_n, parent_labels, B, seed):
    """Bit-exact port of field-core's within-parent permutation stream."""
    groups = {}
    for i, g in enumerate(parent_labels):
        groups.setdefault(str(g), []).append(i)
    stream = mulberry_stream(seed)
    out = [list(range(base_n))]
    for _ in range(B):
        p = list(range(base_n))
        for g in sorted(groups):
            m = groups[g]
            q = fisher_yates(len(m), stream)
            for u, pos in enumerate(m):
                p[pos] = m[q[u]]
        out.append(p)
    return out


def py_field(X, ref, levels, T, perms, ks=range(-4, 5), nested=None, nested_perms=None):
    """Independent numpy route for the JS field core: explicit lens vectors and an SVD frame."""
    a = X[ref]
    p = a.mean(0); p /= np.linalg.norm(p)
    h = X @ p
    w = (X - h[:, None] * p) / (1 + h[:, None])
    s = 1 / np.sqrt(np.mean(np.sum(w[ref] ** 2, 1)))
    u = s * s * np.sum(w * w, 1, keepdims=True)
    L = (2 * s * w + (1 - u) * p) / (1 + u)
    mu = a.mean(0)
    U, S, Vt = np.linalg.svd(a - mu, full_matrices=False)
    alpha = U[:, :3].copy()
    for c in range(3):
        best = 0
        for i in range(1, len(alpha)):
            if abs(alpha[i, c]) > abs(alpha[best, c]) + 1e-12:
                best = i
        if alpha[best, c] < 0:
            alpha[:, c] *= -1
    axes = (alpha.T @ (a - mu)) / S[:3, None]
    sc = {"native": (X - mu) @ axes.T, "lensed": (L - mu) @ axes.T}
    pts = {"ambient-native": X, "ambient-lensed": L}
    for st in ("native", "lensed"):
        v = sc[st]
        pts[f"sphere13-{st}"] = v / np.linalg.norm(v, axis=1, keepdims=True)
        pts[f"plane12-{st}"] = v[:, :2]
    F = np.flatnonzero(~ref)
    out = {}
    for name, Pn in pts.items():
        D2 = np.maximum(np.sum(Pn * Pn, 1)[:, None] + np.sum(Pn * Pn, 1)[None] - 2 * Pn @ Pn.T, 0)
        iu = np.triu_indices(int(ref.sum()), 1)
        gmed = 1 / np.median(D2[np.ix_(ref, ref)][iu])
        for k in ks:
            K = np.exp(-gmed * 2.0 ** k * D2[np.ix_(F, F)])
            Kc = center(K)
            cell = dict(gamma=gmed * 2.0 ** k, deff=effective_dim(K))
            for lv, lab in levels.items():
                labf = np.asarray(lab)[F]
                Y = lambda pp: (labf[pp][:, None] == labf[pp][None, :]).astype(float)
                yn = np.linalg.norm(center(Y(np.arange(len(F)))))
                vals = np.array([np.sum(Kc * Y(np.asarray(pp))) for pp in perms]) / (np.linalg.norm(Kc) * yn)
                cell["align:" + lv] = (vals[0], vals[1:])
                if nested and lv in nested:
                    vals = np.array([np.sum(Kc * Y(np.asarray(pp))) for pp in nested_perms[lv]]) / (np.linalg.norm(Kc) * yn)
                    cell[f"align:{lv}|{nested[lv]}"] = (vals[0], vals[1:])
            if T is not None:
                Tf = T[np.ix_(F, F)]
                iu2 = np.triu_indices(len(F), 1)
                x = K[iu2]
                vals = np.array([np.corrcoef(x, -Tf[np.ix_(pp, pp)][iu2])[0, 1] for pp in map(np.asarray, perms)])
                cell["tree"] = (vals[0], vals[1:])
                for child, parent in (nested or {}).items():
                    par = np.asarray(levels[parent])[F]
                    sel = (par[:, None] == par[None, :])[iu2]
                    vals = np.array([np.corrcoef(x[sel], -Tf[np.ix_(pp, pp)][iu2][sel])[0, 1] for pp in map(np.asarray, nested_perms[child])])
                    cell[f"tree|{parent}"] = (vals[0], vals[1:])
            out[(name, k)] = cell
    return out, s, S[:3] ** 2 / np.sum(S ** 2)


def mulberry_stream(seed):
    """Bit-exact port of rbfMulberry32."""
    state = [seed & 0xFFFFFFFF]

    def rand():
        a = (state[0] + 0x6D2B79F5) & 0xFFFFFFFF
        state[0] = a
        t = imul(a ^ (a >> 15), 1 | a)
        t = (t + imul(t ^ (t >> 7), 61 | t)) & 0xFFFFFFFF ^ t
        return ((t ^ (t >> 14)) & 0xFFFFFFFF) / 4294967296
    return rand


def fisher_yates(n, rand):
    p = list(range(n))
    for j in range(n - 1, 0, -1):
        k = int(rand() * (j + 1))
        p[j], p[k] = p[k], p[j]
    return p


def mulberry_perms(n, B, seed):
    """Bit-exact port of rbfMulberry32 + rbfPermutation."""
    rand = mulberry_stream(seed)
    return [list(range(n))] + [fisher_yates(n, rand) for _ in range(B)]


def imul(a, b):
    return (a * b) & 0xFFFFFFFF


def schema(source, perms_n=999, out=OUT / "schema-bank.json"):
    rows = [json.loads(line) for line in (BANK / "definitions.jsonl").read_text().splitlines()]
    X = np.load(BANK / "vectors.npy").astype(float)
    X /= np.linalg.norm(X, axis=1, keepdims=True)
    ref = np.array([r["split"] == "reference" for r in rows])
    terms = [r["term"] for r in rows]
    fam = [r["family"] for r in rows]
    sub = subfamily(terms, fam, source)
    T = tree_distance(terms, source)
    levels = {"family": fam, "subfamily": sub}
    nested = {"subfamily": "family"}
    payload = dict(G=(X @ X.T).tolist(), ref=ref.tolist(), levels=levels, nested=nested, tree=T.tolist(), perms=perms_n, seed=SEED)
    tmp = OUT / ".schema-input.json"
    tmp.write_text(json.dumps(payload))
    try:
        js = json.loads(subprocess.run(["node", str(HERE / "field.mjs"), str(tmp)], check=True, capture_output=True, text=True).stdout)
    finally:
        tmp.unlink()
    # independent route, same permutations
    F = np.flatnonzero(~ref)
    perms = mulberry_perms(len(F), perms_n, SEED)
    nested_perms = {"subfamily": within_perms(len(F), np.asarray(fam)[F], perms_n, SEED + 1)}
    py, power, explained = py_field(X, ref, levels, T, perms, nested=nested, nested_perms=nested_perms)
    worst = 0.0
    for cell in js["cells"]:
        mine = py[(cell["chart"], cell["k"])]
        worst = max(worst, abs(mine["gamma"] - cell["gamma"]) / cell["gamma"], abs(mine["deff"] - cell["deff"]))
        for stat, summ in cell["stats"].items():
            obs, draws = mine[stat]
            worst = max(worst, abs(obs - summ["observed"]), abs(draws.mean() - summ["mean"]), abs(draws.std(ddof=1) - summ["sd"]))
    worst = max(worst, abs(power - js["lens_power"]), float(np.max(np.abs(explained - np.array(js["reference_pca_explained"])))))
    if worst > 1e-8:
        raise AssertionError(f"JS and numpy routes disagree by {worst:.3e}")
    pairs = [(i, j) for i in range(len(F)) for j in range(i + 1, len(F))]
    by_dist = {}
    for i, j in pairs:
        by_dist.setdefault(int(T[F[i], F[j]]), 0)
        by_dist[int(T[F[i], F[j]])] += 1
    result = dict(
        bank="papers/data/ontology-field (PR 340), 96 Schema.org definitions, Cloudflare @cf/baai/bge-m3",
        bank_sha256=hashlib.sha256((BANK / "vectors.npy").read_bytes()).hexdigest(),
        schema_csv_sha256=hashlib.sha256(Path(source).read_bytes()).hexdigest(),
        levels=dict(family=len(set(fam)), subfamily=len(set(sub)), subfamily_field_pairs=int(sum(1 for i, j in pairs if sub[F[i]] == sub[F[j]]))),
        tree_distance_field_pairs=dict(sorted(by_dist.items())),
        parity_max_abs_diff=worst,
        field=js,
    )
    out.write_text(json.dumps(result, indent=1) + "\n")
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--selftest", action="store_true")
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("atom")
    sc = sub.add_parser("schema"); sc.add_argument("types_csv", help="schemaorg 30.1 types CSV at b997b3ea"); sc.add_argument("--perms", type=int, default=999)
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    if args.cmd == "atom":
        res = atom()
        (OUT / "atom.json").write_text(json.dumps(res, indent=1) + "\n")
        print(json.dumps(res, indent=1)); return 0
    if args.cmd == "schema":
        res = schema(args.types_csv, args.perms)
        print(json.dumps({k: v for k, v in res.items() if k != "field"}, indent=1)); return 0
    ap.print_help(); return 2


if __name__ == "__main__":
    sys.exit(main())
