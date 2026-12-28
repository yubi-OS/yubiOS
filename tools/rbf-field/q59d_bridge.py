"""Post-lock journal audit. Transport every purchase and test untrusted directions.

The two candidate directions use only the query. They omit the time and site.
Sites, notices, record identities and the purchase trace stay source-grounded.
No predicted sign is ever allowed to change a certified answer.
"""

from collections import Counter
from copy import deepcopy

import numpy as np
from q53_data import load
from q54_decoder import unit
from q55_data import batches
from q55_frames import PAST
from q57_cache import stream
from q57_ledger import PART
from q59d_fixture import ROOT, cases, digest, dumps
from q59d_reader import discover, lookup, parse_query, replay, verdict, verify_proof
from q59p_transport import recover


def probes(query):
    f, _ = parse_query(query)
    a, b, v, item = (f[i] for i in ("actor", "recipient", "verb", "item"))
    return [
        s
        for x, y in ((a, b), (b, a))
        for s in (
            f"{x} {PAST[v]} exactly 3 {item} to {y}.",
            f"Exactly 3 {item} were {PART[v]} to {y} by {x}.",
        )
    ]


def inventory():
    journal, words = [], set()
    for bundle, _ in cases():
        a = discover(bundle)
        if a["joint"] is None:
            raise ValueError("incomplete receipt")
        journal.append((bundle, a))
        words.add(a["query"])
        words.update(probes(a["query"]))
        words.update(
            bundle["records"][i["address"]]["body"]["text"] for i in a["trace"]
        )
    words = sorted(words, key=digest)
    return (
        journal,
        words,
        {
            "bundles": len(journal),
            "strings": len(words),
            "input": digest("\n".join(words)),
            "traces": digest(dumps([a for b, a in journal])),
        },
    )


def prepare(folder):
    _, texts, lock = inventory()
    batches(folder, "journal", texts)
    return lock


def measure(folder):
    journal, words, lock = inventory()
    bank, meta = stream(folder, "journal")
    if lock != load(ROOT / "journal-lock.json") or list(bank) != words:
        raise ValueError("journal drift")
    restored = {s: recover(s, bank[s])[0] for s in words}
    metrics = {arm: Counter() for arm in ("source", "active", "passive", "average")}
    trace = Counter()
    for bundle, a in journal:
        copy = deepcopy(bundle)
        copy["query"] = restored[a["query"]]
        for entry in a["trace"]:
            body = copy["records"][entry["address"]]["body"]
            body["text"] = restored[body["text"]]
            trace["bodies"] += 1
        if not replay(copy, a) or not verify_proof(copy, a):
            raise ValueError("proof drift")
        trace.update(replayed=1, proof=len(a["proof"]))
        keys = unit(np.stack([bank[t] for t in probes(a["query"])]))
        h = [None] * (bundle["manifest"]["reports"] + 2)
        trials = {k: h.copy() for k in metrics}
        for c in a["citations"]:
            i, v = c["slot"], c["value"]
            if c["kind"] != "report":
                for trial in trials.values():
                    trial[i] = v
                continue
            diff = (keys[:2] - keys[2:]) @ unit(bank[c["text"]])[0]
            if min(abs(x) for x in (*diff, diff.mean())) < 1e-12:
                raise ValueError("tied probe")
            voice = "passive" if c["text"].startswith("Exactly ") else "active"
            for name, bit in (
                ("source", v % 2),
                ("active", int(diff[0] > 0)),
                ("passive", int(diff[1] > 0)),
                ("average", int(diff.mean() > 0)),
            ):
                trials[name][i] = v - v % 2 + bit
                stats = metrics[name]
                stats["reports"] += 1
                stats[voice] += 1
                stats["correct"] += int(bit == v % 2)
                stats[voice + "_correct"] += int(bit == v % 2)
        for arm, state in trials.items():
            j = lookup(tuple(state))[0]
            stats = metrics[arm]
            possible = a["prediction"] in ("supported", "unknown")
            stats["initially_possible"] += possible
            if j is None:
                stats["defer"] += 1
                continue
            stats["exact_joint"] += dumps(j) == dumps(a["joint"])
            stats["same_verdict"] += verdict(j) == a["prediction"]
            stats["false_exclusion"] += possible and verdict(j) in (
                "contradicted",
                "inconsistent",
            )
    return {
        "lock": lock,
        "vectors": meta,
        "transport": dict(trace),
        "controls": {k: dict(v) for k, v in metrics.items()},
    }
