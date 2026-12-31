#!/usr/bin/env python3
"""Selection-adjusted Gap D regression on the fixed-margin real corpus."""

from concurrent.futures import ProcessPoolExecutor
from functools import partial
import json
import math
from pathlib import Path

import numpy as np

import gapD_lens_power as gap
from gapD_real_corpus_lens import RealCorpusObjective, dfc


SEED = 20260822
TRADES_PER_ROW = 20
CONTROLS = 20
ALPHA = 0.05
N_RANDOM = 150
ROUNDS = 20


def panel(matrix):
    # The Curveball kernel is symmetric: a reverse trade selects the same
    # rows and restores a subset of the same size from the same union.
    # Under the uniform fixed-margin null, conditional on this common center,
    # the input and the 20 new endpoints are exchangeable even at finite time.
    steps = TRADES_PER_ROW * len(matrix)
    rng = np.random.default_rng(SEED)
    center = dfc.curveball(matrix, steps, rng)
    matrices = [matrix] + [dfc.curveball(center, steps, rng) for _ in range(CONTROLS)]
    for sample in matrices:
        if sample.shape != matrix.shape or not np.isin(sample, [0, 1]).all():
            raise ValueError("Expected a binary matrix matching the corpus")
        for axis in (0, 1):
            if not np.array_equal(sample.sum(axis=axis), matrix.sum(axis=axis)):
                raise ValueError("Curveball changed a margin")
    # Canonical ordering keeps reference-set summation independent of labels.
    ordered = sorted(enumerate(matrices), key=lambda item: item[1].tobytes())
    return [(i, dfc.matrix_to_sphere(m)) for i, m in ordered]


def score(target, *, pool):
    # Each endpoint gets the same search budget and random proposals. All
    # other endpoints form its reference, including the real data for controls.
    samples = [sample for i, sample in pool if i == target]
    samples.extend(sample for i, sample in pool if i != target)
    obj = RealCorpusObjective(samples)
    rng = np.random.default_rng([SEED, 1])
    _, best, info, baseline, initial = gap.optimize(
        obj, rng, n_random=N_RANDOM, n_coord_rounds=ROUNDS)
    for row in (initial, info):
        if (not row['guard_pass'] or not math.isfinite(row['null_sd'])
                or row['null_sd'] <= 1e-12):
            raise ValueError(f"Invalid or degenerate fit for endpoint {target}")
    return {'target': target, 'identity_J': baseline, 'best_J': best,
            'guard_rejections': obj.n_rejected, 'evaluations': obj.n_evals}


def adjudicate(rows):
    if [row['target'] for row in rows] != list(range(CONTROLS + 1)):
        raise ValueError("Expected the target and all 20 controls exactly once")
    deltas = []
    for row in rows:
        # One identity fit, random starts and +/- moves on eight coordinates.
        if (row['evaluations'] != 1 + N_RANDOM + 16 * ROUNDS
                or not 0 <= row['guard_rejections'] < row['evaluations']):
            raise ValueError(f"Invalid optimization budget for endpoint {row['target']}")
        delta = row['best_J'] - row['identity_J']
        if not math.isfinite(delta) or delta < 0:
            raise ValueError(f"Invalid gain for endpoint {row['target']}")
        deltas.append(delta)
    real, *null = deltas
    # Count ties against the real target. Include the observed endpoint.
    rank = 1 + sum(delta >= real for delta in null)
    p = rank / len(deltas)
    return {'real_delta_J': real, 'max_control_delta_J': max(null),
            'controls_over_2': sum(d > 2 for d in null),
            'controls': len(null), 'rank': rank, 'rank_p': p, 'alpha': ALPHA,
            'accepted': real > 2 and real > max(null) and p <= ALPHA}


def main():
    archive = Path(__file__).resolve().parents[2] / dfc.REAL_CORPUS_ZIP
    matrix = dfc.load_real_corpus_matrix(archive)
    if matrix.shape != (2286, 9):
        raise ValueError("Expected the binary 2286 x 9 corpus")
    print('GAP_D_PANEL', json.dumps(dict(
        seed=SEED, controls=CONTROLS, trades_per_row=TRADES_PER_ROW,
        random_draws=N_RANDOM, rounds=ROUNDS, alpha=ALPHA,
        design='curveball_common_center')), flush=True)
    pool = panel(matrix)
    rows = []
    with ProcessPoolExecutor(max_workers=3) as workers:
        for row in workers.map(partial(score, pool=pool), range(CONTROLS + 1)):
            rows.append(row)
            delta = row['best_J'] - row['identity_J']
            print('GAP_D_ENDPOINT', json.dumps(dict(row, delta_J_sd=delta),
                                               allow_nan=False), flush=True)
    decision = adjudicate(rows)
    print('GAP_D_SELECTION_GATE', json.dumps(decision, allow_nan=False))
    if not decision['accepted']:
        raise SystemExit("Gap D failed the selection-adjusted real-corpus gate")


if __name__ == '__main__':
    main()
