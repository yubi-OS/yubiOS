"""OMN-268 outcome join. The frozen buyer does not import this module."""

import argparse
import gzip
import json
from pathlib import Path

import numpy as np

DATA = Path(__file__).resolve().parents[2] / "papers/data/rbf-field"
ROOT = DATA / "revisit/occupation"
PANELS = ("original", "reverse")
BUYERS = ("gain", "information", "control")
PAIRED = ("two", "bit", "continuous")
READERS = ("full", "first", "stop", "plurality", "mean", *PAIRED)


def ledger(gold, options, choice, mapping):
    """All denominators include unsuccessful titles and unsupported truths."""
    n = len(gold)
    if not n or options.ndim != 2 or options.shape[0] != n or choice.shape != (n,):
        raise ValueError("row count")
    if np.any(options < 0) or np.any(options >= len(mapping)):
        raise ValueError("invalid group")
    if not (options == choice[:, None]).any(axis=1).all():
        raise ValueError("selection outside its paid menu")
    offered = (options == gold[:, None]).any(axis=1)
    selected = choice == gold
    returned = mapping[choice]
    faithful = returned == choice
    correct = returned == gold
    kept = selected & faithful
    # Can any *correct* transmission survive this channel?
    transmissible = offered & (mapping[gold] == gold)
    accidental = correct & ~faithful
    return {
        "reachable": offered,
        "missed": offered & ~selected,
        "selected": selected,
        "transmissible": transmissible,
        "faithful": faithful,
        "faithfulError": faithful & ~selected,
        "kept": kept,
        "corrupt": selected & ~faithful,
        "accidental": accidental,
        "outsideMenu": accidental & ~offered,
        "returned": correct,
    }


def compare(before, after, cost=0):
    repair = int((~before & after).sum())
    harm = int((before & ~after).sum())
    delta = repair - harm
    return {
        "repair": repair,
        "harm": harm,
        "net": delta,
        "per100": round(100 * delta / cost, 5) if cost else None,
        "utilityChange": round(delta - 0.005 * cost, 5),
    }


def paired(draws, groups, before, after):
    # Draw entire five-digit families, weighting each retained title equally.
    delta = after.astype(int) - before.astype(int)
    count = np.bincount(groups)[draws].sum(axis=1)
    total = np.bincount(groups, weights=delta)[draws].sum(axis=1)
    interval = np.quantile(100 * total / count, [0.025, 0.975])
    return {
        **compare(before, after),
        "pp": round(100 * float(delta.mean()), 5),
        "intervalPP": interval.round(5).tolist(),
    }


def audit(rows, panel, edition, model, occ):
    n = len(rows)
    ids = [r["id"] for r in rows]
    codes = [occ[i][0] for i in ids]
    y = np.array([model["classes"].index(code[:2]) for code in codes])
    families, groups = np.unique([code[:6] for code in codes], return_inverse=True)
    draws = np.random.default_rng(268).integers(
        len(families), size=(9999, len(families))
    )
    prior = np.argmax([r["prior"] for r in rows], axis=1)
    send = {"title": (prior[:, None], prior)}
    summaries = {
        "n": n,
        "families": len(families),
        "slotsPerBuyer": 4 * n,
        "buyers": {},
    }
    for arm in BUYERS:
        traces = [r[edition][arm] for r in rows]
        menus = np.array([z["winners"] for z in traces])
        if menus.shape != (n, 16) or not np.array_equal(menus[:, 0], prior):
            raise ValueError("misaligned empty subset")
        summaries["buyers"][arm] = {
            "missingLevelAttempts": sum(z["levels"].count(None) for z in traces),
            "visitedTruePrefix": int(
                (menus[:, [0, 1, 3, 7, 15]] == y[:, None]).any(axis=1).sum()
            ),
            "distinctOptions": sum(len(set(m)) for m in menus),
            "stopDepths": np.bincount(
                [z["stopMask"].bit_count() for z in traces], minlength=5
            ).tolist(),
        }
        for name in READERS:
            choice = np.array([z["select"][name] for z in traces])
            send[arm + "." + name] = (menus[:, :4] if name in PAIRED else menus, choice)
    for channel, table in model["receiver"].items():
        mapping = np.array(table["winner"])
        if sorted(set(mapping.tolist()) - set(range(22))) or mapping.shape != (22,):
            raise ValueError("invalid receiver")
        outcomes = {k: ledger(y, menu, c, mapping) for k, (menu, c) in send.items()}
        base = outcomes["title"]
        metrics = ("selected", "kept", "returned")
        entries = {}
        for k, values in outcomes.items():
            entries[k] = {name: int(mask.sum()) for name, mask in values.items()}
            if k != "title":
                entries[k]["vsTitle"] = {
                    m: compare(base[m], values[m], 4 * n) for m in metrics
                }
        contrasts = {}
        for a, b in [
            ("gain.full", "gain.mean"),
            ("gain.full", "information.full"),
            ("gain.full", "control.full"),
            ("gain.full", "gain.stop"),
            ("gain.full", "gain.first"),
            ("gain.full", "gain.plurality"),
            ("gain.full", "gain.two"),
            ("gain.two", "gain.bit"),
            ("gain.two", "gain.continuous"),
        ]:
            contrasts[b + " vs " + a] = {
                m: paired(draws, groups, outcomes[a][m], outcomes[b][m])
                for m in ("reachable", *metrics)
            }
        summaries[channel] = {"arms": entries, "contrasts": contrasts}
    return summaries


def score():
    lock = json.loads((ROOT / "lock.json").read_text())
    model = json.loads((ROOT / "model.json").read_text())
    occ = json.loads((DATA / "repair/occupations.json").read_text())["rows"]
    with gzip.open(ROOT / "choices.json.gz", "rt") as f:
        choices = json.load(f)
    results = {}
    for p in PANELS:
        if [r["id"] for r in choices[p]] != lock["split"][p]:
            raise ValueError("ID order or coverage changed")
        results[p] = {e: audit(choices[p], p, e, model, occ) for e in ("new", "old")}
    return results


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=["save", "check"])
    args = cli.parse_args()
    result = score()
    dest = ROOT / "scores.json"
    if args.action == "save":
        with dest.open("x") as f:
            json.dump(result, f, indent=1, allow_nan=False)
            f.write("\n")
    elif json.loads(dest.read_text()) != result:
        raise ValueError("OMN-268 outcome mismatch")
    print(
        "OMN-268 occupation outcomes, 243 titles in each release, both channels verified"
    )
