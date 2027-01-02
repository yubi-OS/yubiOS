"""OMN-268 post-score diagnostic. Change only the reader of six stored captions."""

import argparse
import json
from pathlib import Path

import family_revisit as family
import numpy as np


def diagnose():
    f = family
    packet = f.old.load(f.ROOT / "choices.json")
    models = f.old.load(f.ROOT / "models.json")
    bank, labels, _, _ = f.old.datasets()
    raw = (f.ROOT / "frames.f32").read_bytes()
    if f.old.digest(raw) != f.FRAME_HASH:
        raise ValueError("caption archive changed")
    archived = np.frombuffer(raw, dtype="<f4").reshape(6, 1024)
    out = {}
    features, menu = f.read(bank, labels, archived, out, "frames")
    with np.load(f.ROOT / "channels.npz", allow_pickle=False) as saved:
        for k, values in out.items():
            np.testing.assert_allclose(values, saved[k], rtol=0, atol=1e-12)

    # The six captions are the only inputs to the alternative receivers.
    receivers = dict(zip(f.ARMS, menu.T, strict=True))
    logits = {}
    for key, model in models.items():
        picks, _ = f.choose(features, menu, model, logits, key)
        receivers[key + "_four"] = picks["four"]
    if receivers["native"].tolist() != packet["channel"]["returned"]:
        raise ValueError("frozen receiver drift")

    effects = {}
    for panel in ("field", "properties"):
        data = packet[panel]
        truth = np.asarray(data["truth"])
        effects[panel] = {}
        for key, model in models.items():
            held = ~np.isin(truth, model["families"])
            selected = np.asarray(data[key]["four"])
            effects[panel][key] = {
                name: f.account(
                    truth[held],
                    np.asarray(data["menu"])[held],
                    selected[held],
                    f.deliver(selected, mapping)[held],
                )
                for name, mapping in receivers.items()
            }
    return {
        "status": "post-score diagnostic on six reused captions",
        "sent": f.FAMILIES.tolist(),
        "returned": {k: v.tolist() for k, v in receivers.items()},
        "logits": {k: np.round(v, 8).tolist() for k, v in logits.items()},
        "held": effects,
    }


def verify(actual):
    expected = family.old.load(family.ROOT / "receiver.json")
    for key in family.GROUPS:
        np.testing.assert_allclose(
            actual["logits"][key], expected["logits"][key], rtol=0, atol=1e-6
        )
    if actual | {"logits": expected["logits"]} != expected:
        raise ValueError("caption alternative changed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="write a new diagnostic file")
    args = parser.parse_args()
    report = diagnose()
    if args.output:
        with args.output.open("x", encoding="utf8") as stream:
            json.dump(report, stream, indent=2, allow_nan=False)
            stream.write("\n")
    else:
        verify(report)
    print("Replayed six-caption receiver diagnostic.")
