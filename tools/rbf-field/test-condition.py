"""CPU tests for Q39 masks, prefix equivalence, evidence and candidate handling."""

import torch
import numpy as np
from condition import Frame, Persistent, verify, candidates, unit, bank, Reader, BLOCK

torch.set_num_threads(1)
torch.manual_seed(39)
f = Frame()
assert len(f.docs) == 404 and sum(f.dims) == 1024 * 2 + 64 + 6 + 32 + 36
rows, x, r, q = bank()
assert len(q) == 254 and set(r).isdisjoint(q)
for bad in [np.zeros((1, 1024)), np.full((1, 1024), np.nan), np.ones((1, 99))]:
    try:
        unit(bad)
        raise AssertionError("invalid vector accepted")
    except ValueError:
        pass
y = f.chart(unit(x[q[:2]]))
k = np.exp(-f.gamma * np.maximum(0, 2 - 2 * y @ f.land.T))
z = (1 + np.log(k) / (2 * f.gamma) - f.center @ f.land.T) @ f.inverse / f.scale
np.testing.assert_allclose(z, f.encode(x[q[:2]], profile=True), atol=1e-5)
seq = torch.tensor([[1, 4, 5, 6, 7, 8, 9, 10, 11], [1, 5, 4, 6, 7, 9, 8, 11, 10]])
with torch.inference_mode():
    for arm in "BCD":
        model = Persistent(f, arm).eval()
        data = f.encode(x[q[:2]], model.multi)
        pred = model(data, seq)[0]
        changed = seq.clone()
        changed[:, 5:] += 1
        length = 8 if arm == "D" else 5
        torch.testing.assert_close(pred[:, :length], model(data, changed)[0][:, :length])
        assert not torch.allclose(pred, model(data.flip(0), seq)[0])
        if model.multi:
            assert not torch.allclose(pred, model(data, seq, evidence=seq[:, 1:3])[0])
        if arm == "C":
            c = model
        if arm == "D":
            # Future clean tokens in the same masked block must be invisible.
            for pos in (0, 4):
                live = model(data, seq[:, : pos + 1], tail=True)[0]
                torch.testing.assert_close(pred[:, pos : pos + BLOCK], live, atol=2e-5, rtol=2e-5)
            blocks = candidates(live, seq[:, :5], 5)
            assert blocks.shape == (2, 5, 9)
            best = verify(c, data, blocks)
            assert all(any(torch.equal(a, b) for b in options) for a, options in zip(best, blocks))
print("Q39 mask, memory, channel, profile and verification tests passed")

import condition as study
import json
import sys

for multi in (False, True):
    torch.testing.assert_close(
        f.from_readings(k, multi), f.encode(x[q[:2]], multi, True), atol=1e-5, rtol=1e-5
    )
for bad in [np.zeros((1, 64)), np.ones((1, 64)) * 2, np.ones((1, 63))]:
    try:
        f.from_readings(bad)
        raise AssertionError("bad profile accepted")
    except ValueError:
        pass
with torch.inference_mode():
    # For every slot, vary answers and prove the verifier ignores text beyond EOS.
    data = f.encode(x[q[:2]], True)
    proposals = torch.tensor([[[1, 4, 5, 6, 7, 2, 9, 8, 7], [1, 4, 5, 6, 7, 2, 5, 6, 8]]] * 2)
    assert torch.equal(verify(c, data, proposals), proposals[:, 0])
    for name in sys.argv[1:] or ["A", "An", "B", "Bn", "C", "Cn", "D", "Dn", "E", "En"]:
        reader = Reader(study.ARCHIVE, name)
        profile = reader.profile(x[q[0]])
        assert reader.from_profile(profile) == reader(x[q[:1]], True)[0]
        try:
            reader.from_profile(dict(profile, frame="mismatch"))
            raise AssertionError("wrong frame accepted")
        except ValueError:
            pass
        expected = json.loads((study.ARCHIVE / (name + ".json")).read_text())
        if name == "A":
            saved = json.loads((study.ROOT / "width/width-ambient.json").read_text())
            assert [t["text"] for t in saved] == expected["direct"]["field"]
        # Same batch shape as the locked run.
        texts = reader(x[q[:32]])
        assert texts == expected["direct"]["field"][:32], name
        print(name, "checkpoint and RBF profile OK", flush=True)
