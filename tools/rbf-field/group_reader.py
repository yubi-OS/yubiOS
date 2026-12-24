"""An optional offline candidate reader. All text from the model is unverified."""

import json, argparse, hashlib
from pathlib import Path
import numpy as np
from group_bank import TEST, prompts, training, archive
from group_attention import Reader, read
from integration_data import get
from read_semantics import result
from semantic_packet import atom
from review_bank import record


def load_bank(w, manifest=None):
    if manifest is None:
        cases = TEST
        expected = get("symmetry/fit.json")["banks"]["bank"]["sha256"]
        p = w / "bank"
    else:
        info = json.loads(manifest.read_text())
        cases = info["cases"]
        expected = info["sha256"]
        p = manifest.with_suffix("")
    if not isinstance(cases, list) or not cases:
        raise ValueError("empty bank")
    seen = set()
    for t in cases:
        if not isinstance(t, (list, tuple)) or len(t) != 3:
            raise ValueError("triple")
        a, v, b = [atom(s).casefold() for s in t]
        k = (min(a, b), v, max(a, b))
        if a == b or k in seen:
            raise ValueError("role ambiguity")
        seen.add(k)
    if hashlib.sha256(p.with_suffix(".f32").read_bytes()).hexdigest() != expected:
        raise ValueError("bank binding")
    return cases, archive(p.parent, p.name, prompts(cases, ["{}."])).reshape(
        -1, 4, 1024
    )


def suggest(w, x, mode, manifest=None):
    if mode not in ("mean", "relative", "nearest", "phase", "native", "anchor"):
        raise ValueError("reader")
    cases, bank = load_bank(w, manifest)
    if mode in ("relative", "phase", "native", "anchor"):
        pins = get("symmetry/fit.json")["banks"]
        for k in ["frames", "cross"]:
            if record(w / (k + ".json"), True) != pins[k]:
                raise ValueError("reference binding")
        if mode in ("phase", "native", "anchor"):
            from phase_reader import PhaseReader, NativeReader

            train = training(w)
            model = (
                NativeReader(train)
                if mode == "anchor"
                else PhaseReader(train, all_fits=mode == "native")
            )
        else:
            model = Reader(training(w))
    else:
        model = Cosine()
    proposed = read(model, x[None], bank, cases, mode)[0]
    if proposed["text"] is None:
        return []
    return [dict(proposed, method=mode, bankEvents=len(cases))]


class Cosine:
    # Use the exact untrained baseline branch without constructing the fitted model.
    def logits(self, x, bank, mode):
        if mode not in ("mean", "nearest"):
            raise ValueError("unfitted")
        return Reader.logits(self, x, bank, mode)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("input", type=Path)
    p.add_argument("work", type=Path)
    p.add_argument(
        "--mode",
        choices=["mean", "nearest", "relative", "phase", "native", "anchor"],
        default="mean",
    )
    p.add_argument("--manifest", type=Path)
    p.add_argument("--evidence", type=Path)
    a = p.parse_args()
    print(
        json.dumps(
            result(
                a.input.read_bytes(),
                json.loads(a.evidence.read_text()) if a.evidence else None,
                lambda x: suggest(a.work, x, a.mode, a.manifest),
            ),
            ensure_ascii=False,
        )
    )
