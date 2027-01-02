"""OMN-229. Recount the Q67 stop decision from existing controlled and external evidence."""

import json
from collections import Counter
from pathlib import Path

from q55_frames import FIELDS, VALUES
from q67_replay import choice
from q67_trace import ROOT
from q67e_inference import saved, source_input

OUT = ROOT / "q67-review"


def load(path: Path):
    return json.loads(path.read_bytes())


def signature(e):
    return tuple(e[k] for k in FIELDS)


def evaluate(row, selected, returns):
    """Match one occurrence per hit, recording time losses separately."""
    targets = row["events"] if row["state"] == "asserted" else []
    gold = Counter(signature(e) for e in targets)
    timed = Counter(signature(e) for e in targets if e["day"] is not None)
    direct = Counter(signature(p["fields"]) for p in selected)
    faithful = Counter()
    passed = Counter()
    for pick in selected:
        ack = returns[pick["caption"]]
        if ack["committed"] and ack["committed"]["fields"] == pick["fields"]:
            faithful[signature(pick["fields"])] += 1
        if ack["passive_actor"] == pick["fields"]["actor"]:
            passed[signature(pick["fields"])] += 1
    if "day" in FIELDS or any("day" in p["fields"] for p in selected):
        raise ValueError("revisit day scoring for a new schema")
    # Only identical signed tuples without an outstanding date qualify.
    undated = gold - timed
    return Counter(
        reports=1,
        targets=gold.total(),
        sent=direct.total(),
        correct=(direct & gold).total(),
        extra=(direct - gold).total(),
        nonempty_exact=int(bool(gold) and gold == direct == faithful),
        faithful=(faithful & gold).total(),
        passive=(passed & gold).total(),
        eligible_time=timed.total(),
        qualified_hits=(faithful & undated).total(),
        correct_but_undated=(direct & gold).total() - (direct & undated).total(),
        nonassertable=int(not gold),
        unsupported_report=int(not gold and bool(direct)),
        unsupported_targets=sum(
            any(
                e[k] not in domain
                for k, domain in zip(FIELDS, VALUES[: len(FIELDS)], strict=True)
            )
            for e in targets
        ),
    )


def recount():
    rows = load(ROOT / "q67e/fallback.json")
    trace = saved()
    by_text = {r["text"]: r for r in rows}
    if len(by_text) != len(rows):
        raise ValueError("duplicate bare lookup")
    groups = {}

    def add(key, arm, row, picks):
        stats = groups.setdefault(key, {}).setdefault(arm, Counter())
        stats.update(evaluate(row, picks, trace["returns"]))

    for row, items in zip(rows, trace["commitments"], strict=True):
        for arm in ("bound", "guarded"):
            selected = [m[arm] for m in items if m[arm]]
            for label in (
                "source",
                row["collection"],
                "state_" + row["state"],
                "family_" + row["family"],
            ):
                add(label, arm, row, selected)
    for s, record in zip(source_input()[1], trace["bare_records"], strict=True):
        row = by_text[s]
        for name in ("q56", "q65e", "guarded"):
            p, _ = choice(record, "policy", name)
            for label in ("bare", "bare_" + row["family"]):
                add(label, name, row, [p] if p else [])
    return groups


def run():
    groups = recount()
    original = load(ROOT / "q67e/results.json")
    for label, table in (
        ("source", original["source"]["total"]),
        ("bare", original["vector"]["total"]),
    ):
        for arm, stats in groups[label].items():
            expected = table[arm if label == "source" else "policy_" + arm]
            for key, other in (
                ("faithful", "faithful"),
                ("passive", "passive_hits"),
                ("nonempty_exact", "exact_faithful_positive"),
                ("sent", "outputs"),
                ("correct_but_undated", "unqualified_dated_matches"),
                ("qualified_hits", "faithful_with_day"),
            ):
                if stats[key] != expected[other]:
                    raise ValueError("stage mismatch: " + key)
    p = load(OUT / "preservation.json")
    vetoes = []
    if p["passes"] != 16:
        vetoes.append("preservation")
    if (
        groups["source"]["guarded"]["nonempty_exact"]
        < groups["source"]["bound"]["nonempty_exact"]
    ):
        vetoes.append("source coverage loss")
    if (
        groups["source"]["guarded"]["unsupported_report"]
        or groups["source"]["guarded"]["extra"]
    ):
        vetoes.append("unsupported source output")
    if groups["source"]["guarded"]["correct_but_undated"]:
        vetoes.append("time qualification absent")
    if groups["bare"]["guarded"]["faithful"] <= groups["bare"]["q65e"]["faithful"]:
        vetoes.append("no equal-cost vector gain")
    for field in ("names", "predicate"):
        key = "family_unfamiliar_" + field
        if (
            groups[key]["guarded"]["nonempty_exact"]
            <= groups[key]["bound"]["nonempty_exact"]
        ):
            vetoes.append("no unfamiliar " + field + " gain")
    if not vetoes:
        raise ValueError("manual review required, never promote from a diagnostic")
    return {
        "default": "Q65e",
        "controlled_stop_reasons": vetoes,
        "historical_preservation_passes": p["passes"],
        "journal_control": load(ROOT / "q67/oracle.json")["journals"],
        "strict_natural_f1": {"A": None, "B": None},
        "human_looks_opened": 0,
        "clusters_are_synthetic": True,
        "counts": groups,
    }


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, indent=2, allow_nan=False))
