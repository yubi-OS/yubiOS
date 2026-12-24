"""Do memory interventions alter semantic preferences? Two supplied continuations per card."""

import json, sys
from pathlib import Path
import torch
from torch.nn import functional as F
import numpy as np
from critical_modes import sparse
from grounded import expand
from ordered_reader import restore, output
from ordered_score import compact, get, c, replay
from transformers.modeling_outputs import BaseModelOutput


def directions(h):
    # Fit on reference memory only. Center across examples without flattening site identity.
    h = h[:, :8].detach()
    mean = h.mean(0)
    V = torch.linalg.eigh((h - mean).flatten(0, 1).T @ (h - mean).flatten(0, 1))[1][
        :, -48:
    ]
    sae = sparse(torch.cat([h[:, :1], h], 1).sub(torch.cat([mean[:1], mean])) @ V)

    def edits(z):
        a = sae[:2]((z[:, :8] - mean) @ V).detach()
        val, ix = a.flatten(1).max(1)
        site = ix // 96
        axes = (V @ sae[2].weight.detach()).T[ix % 96]
        changed = torch.zeros_like(z)
        changed[torch.arange(len(z)), site] = axes * val[:, None]
        rng = torch.Generator().manual_seed(342)
        rows = [z, z - changed, z - changed + changed]
        for _ in range(4):
            draw = F.normalize(torch.randn(axes.shape, generator=rng), dim=1)
            t = z.clone()
            t[torch.arange(len(z)), site] -= draw * val[:, None]
            rows.append(t)
        torch.testing.assert_close(rows[2], z)
        return rows

    return edits


@torch.no_grad()
def measure(m, memories, mask):
    cards = get("grounded/cards.json")
    options = [s for row in cards for s in expand(row["concepts"], row["templates"])]
    labels = m.tok(options, padding=True, return_tensors="pt").input_ids
    labels[labels == m.tok.pad_token_id] = -100
    # Split only for peak decoder memory. Each pair sees exactly the same intervention.
    margins = []
    for j, z in enumerate(memories):
        x = z.repeat_interleave(2, 0)
        a = (mask.roll(j - 6, 0) if j >= 7 else mask).repeat_interleave(2, 0)
        scores = []
        for i in range(0, len(x), 16):
            y = labels[i : i + 16]
            log = m.lm(
                encoder_outputs=BaseModelOutput(last_hidden_state=x[i : i + 16]),
                attention_mask=a[i : i + 16],
                labels=y,
                use_cache=False,
            ).logits
            scores.extend(
                (
                    -F.cross_entropy(log.transpose(1, 2), y, reduction="none").sum(1)
                    / (y != -100).sum(1)
                ).tolist()
            )
        margins.append(np.array(scores).reshape(-1, 2) @ np.array([-1, 1]))
    signed = np.stack(margins) * (2 * np.array([a["verified"] for a in cards]) - 1)
    assert np.allclose(signed[0], signed[2], atol=1e-4)
    return dict(
        positive=(signed > 0).sum(1).tolist(),
        mean=signed.mean(1).tolist(),
        repairs=((signed > 0) & (signed[0] <= 0)).sum(1).tolist(),
        losses=((signed <= 0) & (signed[0] > 0)).sum(1).tolist(),
        signed=signed.tolist(),
    )


def run(w, feedback=False):
    d = w / "ordered"
    m = restore(w, d / "34245/correct.pt", 1)
    ref = m.memory(m.frame.x)["encoder_outputs"].last_hidden_state
    patch = directions(ref)
    x = compact(w)[1][:24]
    args = []
    if feedback:
        h = replay(w, d, 0)[:24]
        args = [np.stack([r[1] for r in h]), [r[0] for r in h]]
    r = m.memory(x, *args)
    z = r["encoder_outputs"].last_hidden_state.detach()
    return measure(
        m, patch(z) + [z.roll(j, 0) for j in range(1, 5)], r["attention_mask"]
    )


if __name__ == "__main__":
    output(Path(sys.argv[2]), run(Path(sys.argv[1]), "--feedback" in sys.argv))
