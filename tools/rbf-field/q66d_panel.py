"""Precommit the fresh report strings and scoring strata before inference."""

from q53_data import load, save
from q55_frames import PAST
from q66c_calibration import split
from q66c_scenarios import TRIAL, train

ROOT = TRIAL.parent.parent / "q66d"


def dyad(f):
    return tuple(sorted((f["actor"], f["recipient"])))


def panel():
    historical = load(TRIAL / "reports-gold.json")
    calibration, evaluation = split(historical)
    dev = {dyad(r["fact"]) for r in train()}
    rows = []
    for group, indices in [("calibration", calibration), ("evaluation", evaluation)]:
        for i, b in enumerate(indices):
            f = historical[int(b) * 80]["fact"]
            assert dyad(f) not in dev
            n, v = f["count"], f["verb"]
            distractor = 2 + (n + 3) % 10

            def record(kind, g, text, group=group, b=b):
                rows.append(
                    {
                        "group": group,
                        "pair": int(b),
                        "kind": kind,
                        "fact": g,
                        "report": text,
                    }
                )

            for reverse in (False, True):
                a, r = (
                    (f["recipient"], f["actor"])
                    if reverse
                    else (f["actor"], f["recipient"])
                )
                for neg in (False, True):
                    phrase = "did not " + v if neg else PAST[v]
                    event = f"{a} {phrase} {n} {f['item']} to {r}"
                    note = (
                        f"Entry {distractor} records that {event}."
                        if not reverse
                        else f"{event}, according to entry {distractor}."
                    )
                    record("known", dict(f, actor=a, recipient=r, negative=neg), note)
            if group != "evaluation" or i >= 8:
                continue
            base = dict(f, negative=False)
            for kind, change in [
                ("name", {"actor": "Paola Norwood"}),
                ("verb", {"verb": "forward"}),
                ("zero", {"count": 0}),
                ("one", {"count": 1}),
                ("large", {"count": 25}),
                ("item", {"item": "cartridges"}),
                ("dates", {"date": "2026-11-04"}),
                (
                    "compound",
                    {
                        "actor": "Gil De Leon",
                        "recipient": "Tia Rhodes",
                        "item": "binders",
                        "count": 25,
                        "verb": "dispatch",
                        "date": "2026-11-04",
                    },
                ),
            ]:
                g = dict(base, **change)
                past = dict(PAST, forward="forwarded", dispatch="dispatched")[g["verb"]]
                item = g["item"][:-1] if g["count"] == 1 else g["item"]
                event = f"{g['actor']} {past} {g['count']} {item} to {g['recipient']}"
                if "date" in g:
                    note = f"On 2026-11-04 {event}. The receipt was logged on 2026-11-09 as entry {i + 1}."
                else:
                    note = f"Entry {distractor} records that {event}."
                record(kind, g, note)
    assert len({r["report"] for r in rows}) == len(rows) == 320
    assert not {r["report"] for r in rows}.intersection(load(TRIAL / "reports.json"))
    return rows


if __name__ == "__main__":
    save(ROOT / "routing-panel.json", panel())
