"""Paired grammar and absent-vocabulary controls for the frozen lexical reader."""

from followup_lexical import F, VOCAB
from q55_frames import ITEMS
from q66c_scenarios import NOVEL, UNLISTED


def cases():
    more = "Astrid Blaine Corinne Dorian Elodie Farid Giulia Henrik Imelda Joelle Kofi Lucinda Mahir Neven Oskar Parisa".split()
    verbs = "airlifted carted deeded freighted handcarried posted dispatched entrusted expedited shipped gifted".split()
    # Only the control outside the fixed dictionary needs entirely new forms.
    verbs += "issued loaned parcelled relayed remitted shipped tendered trucked wired forwarded transmitted consigned rented supplied surrendered ceded".split()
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


if __name__ == "__main__":
    import json
    from followup_lexical import BASE, observations

    rows = list(cases())
    assert len(set(t for t, _, _ in rows) - set(observations())) == len(rows) == 160
    print(sorted({f["verb"] for _, g, f in rows if g == "absent_verb"}))
    (BASE / "stress.json").write_text(json.dumps(rows, separators=(",", ":")) + "\n")
