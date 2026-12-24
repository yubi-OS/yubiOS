"""Q20 eight-bit control. Same frozen cuts, dictionary, decoder and return protocol."""

import numpy as np
from group_attention import decode
from group_math import unit
from phase_reader import reciprocal


def walsh(bits):
    masks = (np.arange(256)[:, None] >> np.arange(8)) & 1
    signs = 1 - 2 * ((bits.astype(int) @ masks.T) % 2)
    # Explicit factors are nonconstant. The constant column squares to one.
    j = np.arange(256)
    factor = np.where(j == 1, 2, 1)
    product = signs[:, factor] * signs[:, factor ^ j]
    np.testing.assert_array_equal(product, signs)
    weight = (0.75**8) * (1 / 3) ** masks.sum(1)
    return signs, product, weight


def evaluate(ref, x, b, returns):
    center = ref.mean(0)
    _, _, vt = np.linalg.svd(ref - center, full_matrices=False)
    axes = vt[:8].T
    cut = np.median((ref - center) @ axes, axis=0)

    def bits(rows):
        return ((rows - center) @ axes > cut).astype(int)

    keys = bits(b)
    k, _, weight = walsh(keys)

    def scores(rows):
        q = bits(rows)
        direct, recovered, _ = walsh(q)
        kernel = (recovered * weight) @ k.T
        expected = 0.5 ** (q[:, None] != keys).sum(2)
        np.testing.assert_allclose(kernel, expected, atol=1e-13)
        np.testing.assert_allclose(kernel, (direct * weight) @ k.T, atol=1e-13)
        np.testing.assert_array_equal(direct**2, np.ones_like(direct))
        # Apply the same two-voice pooling as the cosine baseline.
        avg = kernel.reshape(len(rows), -1, 2).mean(-1)
        return np.repeat(100 * avg, 2, axis=-1).reshape(len(rows), -1, 4)

    log = scores(x)
    ids, voice, _ = decode(log, "mean")
    valid = ids >= 0
    masked = log.copy()
    masked[np.arange(len(x)), np.maximum(ids, 0) // 2] = -np.inf
    fallback = decode(masked, "mean")[0]
    # Ties can become unique after deletion. Cache every exclusion for tied rows.
    tie_offers = {}
    if (~valid).any():
        by_event = []
        for j in range(log.shape[1]):
            other = log[~valid].copy()
            other[:, j] = -np.inf
            by_event.append(decode(other, "mean")[0] >= 0)
        for i, choices in zip(
            np.flatnonzero(~valid), np.stack(by_event, axis=1), strict=True
        ):
            tie_offers[str(i)] = np.flatnonzero(choices).tolist()
    after = np.full(len(x), -1)
    if valid.any():
        rows = returns[2 * ids[valid] + voice[valid]]
        after[valid] = decode(scores(rows), "mean")[0]
    return dict(
        ids=ids.tolist(),
        tieOffers=tie_offers,
        after=after.tolist(),
        voice=voice.tolist(),
        fallback=fallback.tolist(),
        queryCells=len(np.unique(bits(x), axis=0)),
        keyCells=len(np.unique(keys, axis=0)),
        distinctRolePairs=int(np.any(keys[::4] != keys[2::4], axis=1).sum()),
    )


def controls(ref, x, b, returns):
    p = unit(ref.mean(0))
    h = ref @ p
    Q = 1 / np.mean((1 - h) / (1 + h))
    rows = (ref, x, b, returns)
    return dict(
        native=evaluate(*rows), inverse=evaluate(*(reciprocal(a, p, Q) for a in rows))
    )
