"""Run the shipping CLI paths on the sealed observations, including source transport.

python tools/rbf-field/q56_runtime.py work53 work54 work55 work56 work56/ssm-q56
"""

import hashlib
import json
import sys
import tempfile
from collections import Counter
from pathlib import Path

import numpy as np
import ssm
import ssm_codec
import ssm_pair
import torch
from q53_model import load_weights
from q55b_generate import Generator


def _digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def _feedback(cache, directory):
    """Exercise the actual offline cache reader. The source bank stays separate."""
    directory.mkdir()
    path = directory / "generated.json"
    path.write_text(json.dumps(list(cache)), encoding="utf-8")
    np.stack(list(cache.values())).astype("<f4").tofile(path.with_suffix(".f32"))
    return ssm.Embeddings(path, False)


def _restore(text, row):
    restored, vector = ssm_codec.unpack(ssm_codec.pack(text, row))
    if restored != text or vector.tobytes() != row.tobytes():
        raise ValueError("SSM1 round trip")
    return vector


def _pair(p, h, source):
    packet = ssm_pair.write_pair(p, h, source)
    a, b, bank = ssm_pair.read_pair(packet)
    if (p, h) != (a, b) or set(bank) != set(ssm_pair.texts(p, h)):
        raise ValueError("SSE1 endpoint or window mismatch")
    if any(x.tobytes() != source[t].tobytes() for t, x in bank.items()):
        raise ValueError("SSE1 vector mismatch")
    return packet, bank[p], bank[h]


def _check(endpoint, proposal, index):
    pick = endpoint["selected"]
    if (
        endpoint["verified"]
        or pick["verified"]
        or endpoint["options"] != proposal["options"]
        or endpoint["route"] != proposal["route"]
        or endpoint["routing_scores"] != proposal["routing_scores"]
        or pick["index"] != index
        or pick["caption"] != proposal["options"][index]["text"]
        or pick["frame"] != proposal["options"][index]["frame"]
    ):
        raise ValueError("runtime disagrees with the frozen list or choice")
    return pick


def _edges(rows):
    codes = {r["id"]: r["text"] for r in rows}
    if len(codes) != 256:
        raise ValueError("incomplete factorial")
    for r in rows:
        group, bits = r["id"].split("-")
        for flip, expected in (
            (1, "supported"),
            (5, "contradicted"),
            (9, "unknown"),
            (3, "unknown" if r["negative"] else "contradicted"),
        ):
            yield (
                r["text"],
                codes[f"{group}-{int(bits, 2) ^ flip:04b}"],
                expected,
                "quantity" if flip == 3 else "main",
            )


def _open_edges(records):
    for row in records:
        for field, label in (
            ("support", "supported"),
            ("conflict", "contradicted"),
            ("missing", "unknown"),
        ):
            yield row[field], row["claim"], label, "open"


def verify(weights, history, fresh, choices, controlled):
    """Source banks feed codecs only. Both decoders see bare vectors and generated caches."""
    torch.set_num_threads(1)
    texts, prose, captions, records, src, cache, groups = history
    new_src, new_cache, new_groups, _ = fresh
    if (len(groups), len(new_groups), len(choices)) != (592, 96, 688):
        raise ValueError("missing observations")
    if set(groups) | set(new_groups) != set(choices):
        raise ValueError("choice keys")
    parsed = {r["text"] for r in controlled}
    panels = {
        "controlled": parsed,
        "development": set(texts) - parsed,
        "english": set(prose),
        "captions": set(captions),
        "fresh": set(new_src),
    }
    if [len(x) for x in panels.values()] != [256, 80, 128, 128, 96]:
        raise ValueError("incorrect split")
    if len(set.union(*panels.values())) != 688:
        raise ValueError("duplicate text")
    gen = Generator(weights)
    model = ssm._selector("q56", weights)
    hybrid = load_weights(weights / "hybrid.npz")
    with np.load(weights / "contrast.npz", allow_pickle=False) as fp:
        contrast = dict(fp)
    stats = {"ssm1": 0, "sse1": 0, "panels": {}, "comparisons": {}}
    with tempfile.TemporaryDirectory() as tmp:
        old = _feedback(cache, Path(tmp) / "old")
        new = _feedback(new_cache, Path(tmp) / "new")
        for name, entries in panels.items():
            bank, embeddings, proposals = (
                (new_src, new, new_groups) if name == "fresh" else (src, old, groups)
            )
            accepted = {"q56": 0, "cosine": 0}
            routes = Counter()
            for t in sorted(entries, key=_digest):
                x = _restore(t, bank[t])
                stats["ssm1"] += 1
                key = _digest(t)
                for arm, selector in (("q56", model), ("cosine", None)):
                    result = ssm.decode(x, gen, embeddings, selector=selector)
                    pick = _check(result, proposals[key], choices[key][arm])
                    accepted[arm] += int(ssm.eligible(pick))
                routes[result["route"]] += 1
            stats["panels"][name] = {
                "n": len(entries),
                "both_selections_matched": len(entries),
                "routes": dict(routes),
                "eligible": accepted,
            }

        for p, h, y, kind in [*_edges(controlled), *_open_edges(records)]:
            packet, a, b = _pair(p, h, src)
            stats["sse1"] += 1
            counts = stats["comparisons"].setdefault(
                kind, {"n": 0, "right": 0, "deferred": 0}
            )
            counts["n"] += 1
            # Use the exact endpoints restored by SSE1, without the text or source bank.
            r = ssm.judge(
                a, b, gen, old, weights, conservative=kind != "open", selector=model
            )
            for endpoint, text in ((r["premise"], p), (r["claim"], h)):
                key = _digest(text)
                _check(endpoint, groups[key], choices[key]["q56"])
            if r["verified"]:
                raise ValueError("generated claim marked verified")
            counts["right"] += int(r["decision"] == y)
            counts["deferred"] += int(r["decision"] == "abstain")
            if kind == "open":
                source = ssm_pair.infer(packet, hybrid, contrast)["decision"]
                counts["source_right"] = counts.get("source_right", 0) + int(
                    source == y
                )
                counts["agreement"] = counts.get("agreement", 0) + int(
                    r["decision"] == source
                )
    return stats


def main(old, prior, previous, dest, weights):
    from q53_data import HERE, load, save, sha
    from q55b_reference import corrected
    from q56_acquire import fresh
    from q56_lock import D, check, history
    from q56_rank import verify_fit

    verify_fit(weights)
    if sha(dest / "choices.json") != sha(D / "choices.json"):
        raise ValueError("changed selection indices")
    lock = load(D / "history.json")
    for name in ("ssm.py", "q56_select.py", *lock["code"]):
        if sha(weights / name) != sha(HERE / name):
            raise ValueError(f"packaged code differs from tested code in {name}")
    for name, digest in lock["files"].items():
        if name.endswith(".npz") and sha(weights / name) != digest:
            raise ValueError(f"packaged model differs from frozen model in {name}")
    hist = history(old, prior, previous)
    check(previous, *hist[-3:], D / "history.json")
    current = fresh(dest)
    if current[-1] != load(D / "new-lock.json"):
        raise ValueError("changed validation stream")
    report = verify(weights, hist, current, load(dest / "choices.json"), corrected())
    save(dest / "runtime.json", report)
    print(report)


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
