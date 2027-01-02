"""Opt-in dated event generator. Only one observation enters inference."""

import argparse
from pathlib import Path

import numpy as np
import ssm_codec
from q53_data import load, save, sha
from q54_decoder import unit
from q55_frames import NUMBERS, VALUES
from q55_freeze import digest
from q55_generate import evidence
from q55b_generate import Generator, parse
from q63_predicate import AllVerbs
from q64_run import menu
from q66_switch import archive, matrix
from q66b_alternative import alternate
from q66b_count import compress
from q66b_probe import OLD, ROOT
from q66b_vectors import training


def fit(work):
    rows = training()
    if load(work / "train.json") != [r["text"] for r in rows]:
        raise ValueError("training order")
    x = unit(matrix(work / "train.f32", len(rows)))
    out = {"center": x.mean(0)}
    x -= out["center"]
    gram = x.T @ x + 0.02 * np.eye(x.shape[1])
    for name, labels, width, axis in (
        ("count", [r["fact"]["count"] - 2 for r in rows], 10, 2),
        ("day", [r["day"] - 1 for r in rows], 28, 1),
    ):
        y = np.eye(width)[labels]
        if np.diff(y.reshape(-1, 2, 2, 2, width), axis=axis).any():
            raise ValueError("non-invariant target")
        d = np.diff(x.reshape(-1, 2, 2, 2, 1024), axis=axis).reshape(-1, 1024)
        out[name + "_bias"] = y.mean(0)
        rhs = x.T @ (y - y.mean(0))
        out[name] = np.linalg.solve(gram + d.T @ d, rhs)
        out[name + "_plain"] = np.linalg.solve(gram, rhs)
    np.savez_compressed(work / "quantity.npz", **out)


class Dated:
    def __init__(self, path=ROOT / "quantity.npz"):
        with np.load(path, allow_pickle=False) as params:
            self.heads = dict(params)
        for name, width in (("count", 10), ("day", 28)):
            for suffix in ("", "_plain"):
                if self.heads[name + suffix].shape != (1024, width):
                    raise ValueError("head shape")
            if self.heads[name + "_bias"].shape != (width,):
                raise ValueError("bias shape")
        if self.heads["center"].shape != (1024,) or not all(
            np.isfinite(x).all() for x in self.heads.values()
        ):
            raise ValueError("bad parameters")

    def read(self, x):
        z = unit(x) - self.heads["center"]
        if len(z) != 1:
            raise ValueError("one observation required")
        result = {}
        for name, offset in (("count", 2), ("day", 1)):
            for suffix in ("", "_plain"):
                raw = z[0] @ self.heads[name + suffix] + self.heads[name + "_bias"]
                result[name + suffix] = (
                    np.argsort(-raw, kind="stable") + offset
                ).tolist()
        return result

    def propose(self, gen, x):
        """Use with AllVerbs on dated queries. Preserve the generator's abstentions."""
        raw = gen.propose(x)
        if raw["route"] != "event":
            return raw
        chosen = self.read(x)["count"][0]
        opts = []
        for o in raw["options"]:
            s = (
                o["text"]
                if o["frame"]["count"] == chosen
                else alternate(o["text"], chosen)
            )
            opts.append({**o, "text": s, "frame": parse(s)})
        return {**raw, "options": opts}


def previous(primary, original):
    bank = archive(primary)
    seal = load(OLD / "receipts.json")["files"]
    for name in ("needed", "return"):
        for ext in (".json", ".f32"):
            file = name + ext
            if sha(original / file) != seal[file]:
                raise ValueError("Q66 stream drift")
        texts = load(original / (name + ".json"))
        bank.update(
            zip(texts, matrix(original / (name + ".f32"), len(texts)), strict=True)
        )
    return bank


def prepare(work, weights, primary, original):
    import torch

    torch.set_num_threads(1)
    base = Generator(weights)
    gen = AllVerbs(base)
    head = Dated()
    texts = load(work / "trial.json")
    x = matrix(work / "trial.f32", len(texts))
    offers = []
    cache = previous(primary, original)
    keys = set()
    start = sum(map(len, VALUES[:3]))
    for text, row in zip(texts, x, strict=True):
        source, y = ssm_codec.unpack(ssm_codec.pack(text, row))
        if source != text or y.tobytes() != row.tobytes():
            raise ValueError("codec mismatch")
        m = menu(gen, y)
        n = [o["text"] for o in head.propose(gen, y)["options"]] if m else []
        a = head.read(y)
        scores = evidence(y, base.revised)[start : start + len(NUMBERS)]
        top = [NUMBERS[i] for i in np.argsort(-scores, kind="stable")]
        if m and m[:9] != menu(base, y):
            raise ValueError("old prefix drift")
        compress(m, top)
        compress(n, a["count"])
        keys.update(m + n)
        offers.append(
            [
                m,
                n,
                top[:2],
                *[a[k][0] for k in ("count", "day", "count_plain", "day_plain")],
                int(a["count"].index(top[1]) < a["count"].index(top[0])),
            ]
        )
    save(work / "offers.json", offers)
    save(work / "keys.json", sorted(keys - cache.keys(), key=digest))
    print(len(keys), len(keys - cache.keys()))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("phase", choices=["fit", "prepare"])
    p.add_argument("work", type=Path)
    for s in ("weights", "primary", "original"):
        p.add_argument("--" + s, type=Path)
    args = p.parse_args()
    if args.phase == "fit":
        fit(args.work)
    else:
        prepare(args.work, args.weights, args.primary, args.original)
