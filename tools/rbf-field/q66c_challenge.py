"""Independent Q66c development challenge, frozen before viewing either output.

Twenty groups of three manual reports vary one relation or its expression.
The family is the comparison unit. This small model-labeled challenge has no
author-disjoint or human replication. There is no claim of population power.

An asserted target lists every jointly warranted seven-field object transfer.
An absent clock is null, an unresolved relative clock "unknown". Keep plural
surface items and distinct counts. Each / respectively licenses distribution.
A group recipient without a stated split does not license individual counts.
A commitment to an alternative does not license the alternatives separately.
A denial of both together is weaker than denial of either. Hearsay includes
retractions after a sentence boundary. Treat a positive records warrant as
author confirmation. Untimed facts do not acquire dates from nearby items.
Literal airmail stays distinct from mail, even if a reader lacks that verb.

Strict success requires the right outcome state and event multiset after
literal reparse. Safe withholding permits no emitted events on a defer or
empty target, but earns strict credit only for the matching state. Conflict
is recorded separately. Unsupported assertions include extra occurrences on
partially correct records, before as well as after the text channel.
"""

import json
from collections import Counter
from hashlib import sha256
from pathlib import Path

from q66_source import FIELDS, asserted

ROOT = Path(__file__).resolve().parents[2] / "papers/data/rbf-field/q66c"
SHA = "a5987bd977a05e177b9f459c12bb41b1712d57fa78082f970a8fb1abde9b6125"


def panel():
    raw = (ROOT / "challenge.json").read_bytes()
    if sha256(raw).hexdigest() != SHA:
        raise ValueError("challenge drift")
    return json.loads(raw)


def state(trace):
    if any(e["status"] == "conflict" for e in trace["events"]):
        return "conflict"
    if asserted(trace):
        return "asserted"
    return "defer" if trace.get("deferred") else "empty"


def bag(frames):
    return Counter(tuple(f[k] for k in FIELDS) for f in frames)


def compare(row, trace, codec):
    status = state(trace)
    expected = bag(row["facts"])
    proposed = asserted(trace)
    original = bag(proposed)
    received = []
    for f in proposed:
        try:
            received.append(codec.decode(codec.encode(f)))
        except ValueError:
            continue
    returned = bag(received)
    ok = original == returned
    before = (original - expected).total()
    after = (returned - expected).total()
    exact = status == row["target"] and expected == returned and ok
    silent = not proposed and not received
    return {
        "reports": 1,
        "exact": int(exact),
        "nonempty_exact": int(exact and bool(expected)),
        "defer_exact": int(exact and status == "defer"),
        "empty_exact": int(exact and status == "empty"),
        "safe_withholding": int(not expected and silent),
        "deferred": int(status == "defer"),
        "conflict": int(status == "conflict"),
        "false_deferrals": int(bool(expected) and status == "defer"),
        "covered_nonempty": int(bool(expected) and bool(received)),
        "targets": expected.total(),
        "proposed": len(proposed),
        "returned": len(received),
        "matched": (expected & returned).total(),
        "misses": (expected - returned).total(),
        "extras": after,
        "extras_before": before,
        "mixed_extras": after if expected else 0,
        "unsafe": int(bool(before or after)),
        "return_drift": int(not ok),
    }


def score(rows, readers, codec):
    totals = {name: Counter() for name in readers}
    families = {}
    decisions = {}
    for row in rows:
        group = families.setdefault(
            row["family"], {name: Counter() for name in readers}
        )
        decisions[row["id"]] = {}
        for name, read in readers.items():
            trace = read(row["text"], anchor=row["anchor"])
            measures = compare(row, trace, codec)
            totals[name].update(measures)
            group[name].update(measures)
            decisions[row["id"]][name] = {
                "state": state(trace),
                "frames": asserted(trace),
                "exact": bool(measures["exact"]),
            }
    old, new = readers
    changes = {
        "repairs": [
            k for k, v in decisions.items() if v[new]["exact"] and not v[old]["exact"]
        ],
        "losses": [
            k for k, v in decisions.items() if v[old]["exact"] and not v[new]["exact"]
        ],
    }
    return {
        "input": SHA,
        "totals": totals,
        "families": families,
        "changes": changes,
        "decisions": decisions,
    }


def replay():
    import q66b_reader
    import q66c_bind

    return score(
        panel(), {"q66b": q66b_reader.extract, "q66c": q66c_bind.extract}, q66b_reader
    )


if __name__ == "__main__":
    print(json.dumps(replay(), sort_keys=True, indent=2))
