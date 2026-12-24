"""Cross-check independent implementation with the historical run and original NumPy code."""

import json
import sys
from pathlib import Path

import numpy as np
import torch
from axis_data import OUT, N, digest
from axis_freeze import choices, inputs, load_maps, unit


def historical(old):
    from q49_data import block

    records = json.loads((OUT.parent / "q49/lock.json").read_text())
    assert digest((old / "votes.npz").read_bytes()) == records["frozen"]["votes.npz"]
    A = load_maps(old / "maps.npz")
    previous = np.load(old / "votes.npz")
    alignment = []
    rates = []
    hits = 0
    for i in range(40):
        path = old / f"{i}.f32"
        assert digest(path.read_bytes()) == records["inputs"][str(i)]
        rows = unit(torch.from_numpy(np.fromfile(path, "<f4").astype(float).reshape(-1, 1024)))
        visible = block(i)[3]
        bank = rows[:24].reshape(6, 2, 2, 1024)[visible]
        x = rows[148:244].reshape(6, 2, 8, 1024)[visible]
        check = choices(x.reshape(80, 1024), bank, A)[0]["full"].numpy().reshape(5, 2, 8)
        assert np.array_equal(check, previous[f"{i}b_full"].reshape(6, 2, 8)[visible])
        rates.append(float((check == np.arange(10).reshape(5, 2, 1)).mean()))
        hits += int((check == np.arange(10).reshape(5, 2, 1)).sum())
        contrast = unit(x[:, 0] - x[:, 1])
        val = (1 - (contrast[:, ::2] - contrast[:, 1::2]).square().sum(-1) / 2).square()
        alignment.append(val.numpy().mean())
    assert hits == 1613 and abs(np.mean(alignment) - 0.9903196777256034) < 1e-12
    return_data = {"alignment": alignment, "accuracy": rates}
    print("Original full hits and native alignment", hits, np.mean(alignment))
    return return_data


def verify(root):
    from q49_model import read

    votes = np.load(root / "calls.npz")
    A = dict(np.load(root / "maps.npz"))
    worst = 0.0
    t = load_maps(root / "maps.npz")
    for i in range(N):
        bank, _, ref, test = inputs(root, i)
        k = bank.numpy().reshape(5, 4, 1024)
        for name, j in [("former", 0), ("repeat", 1)]:
            x = test[:, j].reshape(80, 1024)
            sim = (x.numpy() @ k.reshape(20, -1).T).reshape(80, 10, 2)
            original, margins, _ = read(x.numpy(), k, sim, A)
            key = f"{i}_{name}_"
            assert np.array_equal(votes[key + "full"], original["full"])
            assert np.array_equal(votes[key + "nearest"], sim.max(2).argmax(1))
            worst = max(worst, abs(votes[key + "margin"] - margins["full"]).max())
            # Independent array-only identity via distance between unit contrast vectors.
            z = x.numpy().reshape(5, 2, 8, 1024)
            delta = z[:, 0] - z[:, 1]
            u = delta / np.linalg.norm(delta, axis=-1, keepdims=True)
            cos = (u[:, ::2] * u[:, 1::2]).sum(-1)
            h = unit(test[:, j, 0] - test[:, j, 1])
            alt = 1 - (h[..., 0, :] - h[..., 1, :]).square().sum(-1) / 2
            np.testing.assert_allclose(cos, alt.reshape(5, 4).numpy(), atol=1e-12, rtol=0)
            # All arms must agree with calls using canonical slot order.
            for arm, v in choices(x, bank, t, ref[:, j])[0].items():
                assert np.array_equal(v.numpy(), votes[key + arm]), arm
            for arm, v in choices(x[:1], bank, t, ref[:, j])[0].items():
                assert v.item() == votes[key + arm][0]
    assert worst < 1e-10
    print("Original NumPy versus independent PyTorch, 6400 calls. Maximum difference", worst)


if __name__ == "__main__":
    if sys.argv[1] == "historical":
        historical(Path(sys.argv[2]))
    else:
        verify(Path(sys.argv[1]))
