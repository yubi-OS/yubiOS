"""Paired grammar and absent-vocabulary controls for the frozen lexical reader."""

import argparse
import json
from pathlib import Path

from followup_lexical import (
    BASE,
    VOCAB,
    F,
    acquire,
    infer,
    inputs,
    observations,
    read,
    recount,
)
from q55_frames import ITEMS
from q66c_scenarios import NOVEL, UNLISTED


def cases():
    more = [
        "Astrid",
        "Blaine",
        "Corinne",
        "Dorian",
        "Elodie",
        "Farid",
        "Giulia",
        "Henrik",
        "Imelda",
        "Joelle",
        "Kofi",
        "Lucinda",
        "Mahir",
        "Neven",
        "Oskar",
        "Parisa",
    ]
    verbs = [
        "airlifted",
        "carted",
        "deeded",
        "freighted",
        "handcarried",
        "posted",
        "dispatched",
        "entrusted",
        "expedited",
        "shipped",
        "gifted",
    ]
    # Only the control outside the fixed dictionary needs entirely new forms.
    verbs += [
        "issued",
        "loaned",
        "parcelled",
        "relayed",
        "remitted",
        "shipped",
        "tendered",
        "trucked",
        "wired",
        "forwarded",
        "transmitted",
        "consigned",
        "rented",
        "supplied",
        "surrendered",
        "ceded",
    ]
    verbs = sorted(set(verbs) - set(VOCAB["positive"]))
    assert len(verbs) >= 8 and not set(more).intersection(VOCAB["names"])
    common = [v for v in UNLISTED if v.endswith("ed")][:16]
    for i, v in enumerate(common):
        pair = (NOVEL[i], NOVEL[-1 - i])
        n, item = 2 + (i * 7 + 2) % 10, ITEMS[(i * 3 + 4) % 10]
        for x, y in (pair, pair[::-1]):
            for group, a, b, verb, template in (
                ("active", x, y, v, "Yesterday {a} {verb} {n} {item} to {b}."),
                ("passive", x, y, v, "{n} {item} were {verb} to {b} by {a}."),
                ("recipient_first", x, y, v, "To {b}, {a} {verb} {n} {item}."),
                ("absent_name", more[i], y, v, "{a} {verb} {n} {item} to {b}."),
                (
                    "absent_verb",
                    x,
                    y,
                    verbs[i % len(verbs)],
                    "{a} {verb} {n} {item} to {b}.",
                ),
            ):
                text = template.format(a=a, b=b, n=n, verb=verb, item=item)
                yield (
                    text,
                    group,
                    dict(zip(F, (a, b, verb, n, item, False), strict=True)),
                )


def panel():
    rows = list(cases())
    if len({t for t, _, _ in rows} - set(observations())) != 160 or len(rows) != 160:
        raise ValueError("overlap or duplicate")
    if rows != [tuple(row) for row in read(BASE / "stress.json")]:
        raise ValueError("challenge changed")
    return rows


def verify(write=False):
    rows = panel()
    bank, metadata = inputs(BASE / "challenge")
    choices = infer(bank, metadata, [t for t, _, _ in rows])
    results = recount(choices, [(group, f) for _, group, f in rows])
    for g in ("active", "passive", "recipient_first", "absent_verb"):
        subset = [
            (f, r) for (_, kind, f), r in zip(rows, choices, strict=True) if kind == g
        ]
        for name, totals in results[g].items():
            pairs = 0
            for (u, a), (v, b) in zip(subset[::2], subset[1::2], strict=True):
                if v != {**u, "actor": u["recipient"], "recipient": u["actor"]}:
                    raise ValueError("bad reversal")
                pairs += int(
                    a[name]["choice"] == a[name]["expanded"] == u
                    and b[name]["choice"] == b[name]["expanded"] == v
                )
            totals["complete_pairs"] = pairs
    for name, data in (("stress-choices", choices), ("stress-scores", results)):
        path = BASE / (name + ".json")
        if write:
            with path.open("x") as out:
                json.dump(data, out, sort_keys=True, separators=(",", ":"))
                out.write("\n")
        if read(path) != data:
            raise ValueError(name)
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--acquire", type=Path)
    action.add_argument("--write", action="store_true")
    parser.add_argument("--output", type=Path, default=BASE / "challenge")
    args = parser.parse_args()
    if args.acquire:
        acquire(args.acquire, args.output, [t for t, _, _ in panel()])
    else:
        for g, v in verify(args.write).items():
            print(
                g,
                [
                    (
                        k,
                        x["offered"],
                        x["direct"],
                        x.get("closed_faithful"),
                        x["expanded_faithful"],
                        x.get("complete_pairs"),
                    )
                    for k, x in v.items()
                ],
            )
