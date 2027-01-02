"""Freeze input-only text and eight-slot memory before examining outcomes."""

import argparse, json
from pathlib import Path
import numpy as np
import torch
from transformers.modeling_outputs import BaseModelOutput
from ordered_reader import restore, proposals, output, write_beams
from ordered_train import digest
from integration_data import get, c
from group_bank import archive, sources


@torch.inference_mode()
def run(w, root):
    X = archive(w, "held", sources()["held"])
    torch.set_num_threads(1)
    old = c.Reader(c.ARCHIVE, "E")(X)
    p = root / "ordered/34245/correct.pt"
    assert (
        digest(p)
        == get("reconstruction/training.json")["training"]["34245/correct.json"][
            "checkpoint"
        ]
    )
    for k, h in get("integration/inputs.json")["sha256"].items():
        if k.startswith("flan/"):
            assert digest(root / k) == h
    m = restore(root, p, 4)
    h = m.memory(X)["encoder_outputs"].last_hidden_state
    np.save(w / "slots.npy", h[:, :8].numpy())

    # Same empty prefix, altered memory row order. The end marker stays fixed.
    def logits(a):
        return m.lm(
            encoder_outputs=BaseModelOutput(last_hidden_state=a),
            decoder_input_ids=torch.zeros(len(a), 1, dtype=torch.long),
            use_cache=False,
        ).logits[:, 0]

    v = logits(h)
    u = logits(h[:, [7, 6, 5, 4, 3, 2, 1, 0, 8]])
    output(
        w / "permutation.json",
        dict(
            maxLogitDelta=float((v - u).abs().max()),
            changed=int((v.argmax(1) != u.argmax(1)).sum()),
        ),
    )
    pred = proposals(m, X)
    output(
        w / "strings.json",
        dict(Q39E=old, bridge=[r[0] if r else "" for r in pred], beams=pred),
    )
    output(
        w / "dense.json",
        list(dict.fromkeys(s for s in old + [r[0] for r in pred if r] if s.strip())),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("work", type=Path)
    p.add_argument("root", type=Path)
    a = p.parse_args()
    run(a.work, a.root)
