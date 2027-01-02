"""Real character phases for one observation against declared four-form keys."""

import numpy as np
from group_math import H


def characters(scores):
    """Last axis in I,V,R,RV order. Output in 1,R,V,RV order."""
    a = np.asarray(scores, dtype=float)
    if a.shape[-1:] != (4,) or not np.isfinite(a).all():
        raise ValueError("four finite key scores required")
    return a @ H / 4


def mixed(a):
    """Boolean Möbius coefficient for the set containing both edits."""
    return (a[..., 3] - a[..., 2]) - (a[..., 1] - a[..., 0])


def channels(a):
    m, r, v, j = np.moveaxis(characters(a), -1, 0)
    # V times RV transforms as R. Soft normalization keeps the scale of a score.
    product = v * j / np.sqrt(v * v + j * j + 1e-12)
    return np.stack((m, r, product), axis=-1)


def power(a):
    # Autocorrelation is indexed by relative shifts, never absolute role labels.
    return characters(a) ** 2
