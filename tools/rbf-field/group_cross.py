"""Frozen FLAN decoder cross-attention interventions. No candidate memory or training."""

from contextlib import contextmanager, ExitStack
import sys, json
from pathlib import Path
import torch
import numpy as np
from ordered_reader import restore, proposals
from group_bank import sources, archive
from group_freeze import digest, save
from integration_data import get


def rotation(y, position):
    # Adjacent pairs never cross attention heads.
    a = (position.float() / 8)[None, :, None]
    z = y.float().reshape(*y.shape[:2], -1, 2)
    p, q = z.unbind(-1)
    return (
        torch.stack((p * a.cos() - q * a.sin(), p * a.sin() + q * a.cos()), -1)
        .reshape(y.shape)
        .to(y)
    )


@contextmanager
def intervene(lm, mode):
    if mode not in ("rotary", "additive"):
        raise ValueError("mode")
    with ExitStack() as hooks:
        state = {}

        def locate(module, args, kw):
            n = args[0].shape[1]
            end = kw["query_length"]
            pos = torch.arange(n, device=args[0].device) + end - n
            state["q"] = pos
            if mode == "additive" and kw.get("position_bias") is None:
                length = kw["key_value_states"].shape[1]
                keys = torch.arange(length, device=pos.device)
                # T5 shares the first layer's position bias across all layers.
                kw["mask"] = kw["mask"] + (keys[None, :] - pos[:, None])[None, None] / 8
            return args, kw

        for layer in lm.decoder.block:
            a = layer.layer[1].EncDecAttention
            assert a.key_value_proj_dim % 2 == 0
            hooks.enter_context(a.register_forward_pre_hook(locate, with_kwargs=True))
            if mode == "rotary":
                hooks.enter_context(
                    a.q.register_forward_hook(lambda m, i, y: rotation(y, state["q"]))
                )
                hooks.enter_context(
                    a.k.register_forward_hook(
                        lambda m, i, y: rotation(
                            y, torch.arange(y.shape[1], device=y.device)
                        )
                    )
                )
        yield


@torch.inference_mode()
def run(w, root, d):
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
    model = restore(root, p, 4)
    x = archive(w, "held", sources()["held"])
    args = model.memory(x[:4])
    prefix = torch.tensor([[0, 3, 7, 11]] * 4)

    def check():
        full = model.lm(**args, decoder_input_ids=prefix, use_cache=False).logits
        past = None
        for j in range(4):
            out = model.lm(
                **args,
                decoder_input_ids=prefix[:, j : j + 1],
                past_key_values=past,
                use_cache=True
            )
            past = out.past_key_values
            torch.testing.assert_close(
                out.logits[:, 0], full[:, j], atol=2e-4, rtol=1e-4
            )
        return full

    baseline = check()
    out = {}
    for mode in ["rotary", "additive"]:
        with intervene(model.lm, mode):
            v = check()
            assert (v - baseline).abs().max() > 1e-3
            pred = proposals(model, x)
            out[mode] = [r[0] if r else "" for r in pred]
        torch.testing.assert_close(check(), baseline)
    save(d / "cross-attention.json", out)
    texts = list(dict.fromkeys(t for v in out.values() for t in v if t.strip()))
    (w / "intervention.json").write_text(json.dumps(texts))


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
