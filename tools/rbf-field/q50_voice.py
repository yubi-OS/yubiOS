"""One-sided cross-voice maps trained solely on the first 32 historical reference menus."""

import sys
from itertools import islice
from pathlib import Path

import numpy as np
from q50_model import H, dot, hist, unit


def contrast(r, j):
    a = r.reshape(-1, 2, 2, 2, 2, 1024)
    return np.einsum("efyvpd,yp->efvd", a, H[j].reshape(2, 2, 2)[:, 0, :]) / 4


def train(root):
    refs = np.concatenate([r for _, _, r in islice(hist(root), 32)])
    maps = {}
    for key, j in (("role", 0), ("position", 1)):
        u = unit(contrast(refs, j)).reshape(-1, 2, 1024)
        basis = np.linalg.svd(u.reshape(-1, 1024), full_matrices=False)[2][:64].T
        a, b = (u @ basis).transpose(1, 0, 2)
        l, _, rt = np.linalg.svd(a.T @ b + 0.1 * np.eye(64))
        maps[key + "B"] = basis
        maps[key + "R"] = l @ rt
    return maps


def measure(x, k, r, maps, truth):
    # Pick one construction, then infer voice from that bank. Target the other voice.
    event = (x @ k.reshape(-1, 1024).T).reshape(len(x), -1, 4).max(2).argmax(1)
    sim = np.einsum("nd,nfkd->nfk", x, r[event]).reshape(len(x), 2, 2, 2, 2)
    f = sim.max((2, 3, 4)).argmax(1)
    v = sim[np.arange(len(x)), f].max((1, 3)).argmax(1)
    c = r.reshape(-1, 2, 2, 2, 2, 1024).mean((2, 4))
    out = {"correctVoice": int((v == truth).sum())}
    for label, voice in (("blind", v), ("oracle", truth)):
        sel = event, f, voice
        z = x - c[sel]
        order = dot(z, contrast(r, 2)[sel])
        for key, j in (("role", 0), ("position", 1)):
            axes = unit(contrast(r, j))
            other = axes[event, f, 1 - voice]
            B, R = maps[key + "B"], maps[key + "R"]
            zz = z @ B
            moved = z + (np.where(voice[:, None] == 0, zz @ R, zz @ R.T) - zz) @ B.T
            prefix = label + key
            if label == "blind":
                out[key + "Residual"] = float((1 - dot(zz, zz) / dot(z, z)).mean())
                out[key + "Alignment"] = float((dot(axes[sel], other) ** 2).mean())
            for method, s in (
                ("within", dot(z, axes[sel])),
                ("identity", dot(z, other)),
                ("flip", -dot(z, other)),
                ("map", dot(moved, other)),
            ):
                if j == 1:
                    s = s * order
                out[prefix + method] = 2 * event + (s < 0)
    return out


if __name__ == "__main__":
    np.savez_compressed(sys.argv[2], **train(Path(sys.argv[1])))
