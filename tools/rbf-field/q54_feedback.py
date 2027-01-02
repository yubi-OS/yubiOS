"""Single-vector hypothesis generation and optional BGE-M3 feedback.

No original text, label, lookup bank or other observations are used. Live
mode sends generated candidates to Cloudflare, only by explicit request.
"""

import argparse
import re
import sys
from pathlib import Path

import numpy as np
import torch
from q54_decoder import BOS, EOS, LIMIT, Generator, decode, unit


class Beam:
    def __init__(self, path):
        with np.load(path, allow_pickle=False) as checkpoint:
            self.vocab = checkpoint["vocabulary"].tolist()
            self.model = Generator(len(self.vocab)).eval()
            self.model.load_state_dict(
                {k: torch.from_numpy(checkpoint[k]) for k in self.model.state_dict()}
            )
            self.mean = checkpoint["mean"]
            self.weights = torch.from_numpy(checkpoint["lexical"])

    @torch.inference_mode()
    def __call__(self, row, width=8):
        x = unit(row)
        if (
            x.shape != (1, 1024)
            or type(width) is not int
            or not 1 <= width <= min(32, len(self.vocab) - EOS - 1)
        ):
            raise ValueError(
                "expected one vector and width 1..32 within the output vocabulary"
            )
        z = torch.FloatTensor(x - self.mean)
        ctx, prior = self.model.context(z, z @ self.weights)
        state = ctx[None]
        seq = torch.tensor([[BOS]])
        score = torch.zeros(1)
        for i in range(LIMIT):
            prev = seq[:, -1:]
            done = prev[:, 0] == EOS
            if done.all():
                break
            out, state = self.model(prev, ctx.expand(len(seq), -1), state)
            logits = self.model.logits(out[:, 0], prior)
            logits[:, : EOS + int(i == 0)] = -torch.inf
            logp = torch.log_softmax(logits, dim=1)
            # A finished caption stays eligible at exactly its terminal score.
            logp[done] = -torch.inf
            logp[done, EOS] = 0
            score, where = torch.topk((score[:, None] + logp).flatten(), width)
            parent = where // len(self.vocab)
            seq = torch.cat([seq[parent], (where % len(self.vocab))[:, None]], 1)
            state = state[:, parent, :].contiguous()
        result = []
        for ids in seq[:, 1:].tolist():
            if EOS in ids:
                ids = ids[: ids.index(EOS)]
            text = re.sub(r"\s+([,.:;!?])", r"\1", " ".join(self.vocab[i] for i in ids))
            result.append(text[:1].upper() + text[1:])
        return result


def choose(x, strings, candidates):
    v = unit(x)
    if (
        v.shape != (1, 1024)
        or not strings
        or np.asarray(candidates).shape != (len(strings), 1024)
    ):
        raise ValueError("candidate alignment")
    cos = unit(candidates) @ v[0]
    j = int(np.argmax(cos))
    return {
        "caption": strings[j],
        "index": j,
        "cosine": float(cos[j]),
        "candidates": len(strings),
        "verified": False,
    }


def main(argv=None):
    import json

    from ssm_codec import _raw

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("src", type=Path)
    parser.add_argument("--weights", type=Path, required=True)
    parser.add_argument(
        "--cloudflare",
        action="store_true",
        help="Send generated captions for a live feedback pass.",
    )
    a = parser.parse_args(argv)
    try:
        torch.set_num_threads(1)
        x = _raw(a.src)
        beam = Beam(a.weights)
        items = list(dict.fromkeys(decode(a.weights, x) + beam(x)))
        if a.cloudflare:
            from ssm_text import cloudflare

            out = choose(x, items, cloudflare(items))
        else:
            out = {"candidates": items, "verified": False}
        print(json.dumps(out, ensure_ascii=False))
    except (ValueError, KeyError, OSError, RuntimeError) as exc:
        print(f"q54_feedback: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
