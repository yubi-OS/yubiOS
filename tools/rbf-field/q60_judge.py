"""Check the actual SSM judgment path against both unverified endpoint choices."""

from collections import Counter

import ssm
from nexus_blind import Offline
from q53_data import load
from q55_freeze import digest
from q60_acquire import read
from q60_run import runtime
from q60_verify import judge, pairs_for, replay
from q60_verify import read as parse_source


def report(folder, weights):
    src, _, bank, _ = read(folder)
    chosen = load(folder / "selected.json")
    texts = [r["text"] for r in load(folder / "panel.json")]
    pairs = pairs_for(texts, [parse_source(t) for t in texts])
    gen, base, joint = runtime(weights, folder)
    result = {}
    for name, reader in (("q56", base), ("joint60", joint)):
        stats = Counter()
        for i, j in pairs:
            a, b = texts[i], texts[j]
            out = ssm.judge(
                src[a], src[b], gen, Offline(bank), weights, selector=reader
            )
            expected = [chosen[digest(t)][name] for t in (a, b)]
            endpoints = [out[k] for k in ("premise", "claim")]
            if (
                out["verified"]
                or out["reader"] != "event"
                or any(x["verified"] or x["selected"]["verified"] for x in endpoints)
                or [x["selected"]["caption"] for x in endpoints] != expected
            ):
                raise ValueError("SSM judgment drift")
            stats[out["decision"]] += 1
            proof = judge(a, b, captions=expected)
            if proof is not None:
                if (
                    not replay(proof, a, b)
                    or proof["prediction"] != out["decision"]
                    or out["decision"] != "contradicted"
                ):
                    raise ValueError("inconsistent contradiction receipt")
                stats["source_checked"] += 1
            # Test the same similarity gate used by conservative SSM judgment.
            stats["below_gate"] += not all(
                ssm.eligible(x["selected"]) for x in endpoints
            )
        result[name] = dict(stats)
    return {"pairs": len(pairs), "readers": result}
