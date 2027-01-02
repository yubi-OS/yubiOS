"""OMN-272. Calibrate the two frozen OMN-250 heads on grouped source edits."""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

import numpy as np

import isolation_reader as reader

TOOLS = Path(__file__).resolve().parent
DATA = TOOLS.parents[1] / "papers/data/rbf-field"
ROOT = DATA / "followup/calibration"
FIT = DATA / "q66d/isolation/fit.npz"
GRID = (0.0, 0.5, 1.0)
LOCK = {
    ROOT
    / "PLAN.md": "775c26fb8e66c48713d358aec35abc678f7efcd1e227399290466c636b3a4149",
    ROOT
    / "sources.json": "681451699f72afaba16c8ea23a96f4da8dff0ee5c0d2badbbde270a8a55214b5",
    FIT: "611e6f812bacfb5b003e5cf96634e69570d78576b5919f98013ddcf51a744b02",
    TOOLS
    / "isolation_reader.py": "af07689e3404287866fe60f5a6ca26ee643fb7db829cf144f87deda12bd5d6fc",
    TOOLS
    / "ssm_codec.py": "3efe946626dc5af1fc263cf2ae65fb3563517868d75d7d1aace0aa71eedfd61b",
    TOOLS
    / "vector_codec.py": "cd562a426f52767e9d7f65de9e3b084438a47b72880b01f79a20b4191b36837d",
}


def require(test, message):
    if not test:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def record(name, value, save=False):
    path = ROOT / name
    rendered = (
        json.dumps(
            value,
            sort_keys=True,
            ensure_ascii=False,
            separators=(",", ":"),
            allow_nan=False,
        )
        + "\n"
    )
    if save:
        with path.open("x") as stream:
            stream.write(rendered)
    else:
        require(path.read_text() == rendered, f"replay mismatch in {name}")


def pair(seed):
    """One named participant if available. Fill pronouns with distinct synthetic names."""
    code = seed["source"].split("/")[-1]
    return seed["mention"] or "Cedar" + code, "Rowan" + code


def validate(data):
    require(set(data) == {"calibration", "evaluation"}, "partition")
    credits, works, excerpts, people = set(), set(), set(), set()
    for part, expected in (("calibration", 30), ("evaluation", 12)):
        require(len(data[part]) == expected, "cluster count")
        for row in data[part]:
            authors = {p.strip().casefold() for p in row["credits"]}
            require(authors and "" not in authors and not credits & authors, "credits")
            require(row["source"] not in works, "book")
            require(row["excerpt"].casefold() not in excerpts, "excerpt")
            names = (
                pair(row)
                if part == "calibration"
                else (row["sender"], row["recipient"])
            )
            current = {name.casefold() for name in names}
            require(len(current) == 2 and not current & people, "participant")
            credits.update(authors)
            works.add(row["source"])
            people.update(current)
            excerpts.add(row["excerpt"].casefold())


def inputs():
    for path, expected in LOCK.items():
        require(sha(path) == expected, f"input changed {path.name}")
    data = json.loads((ROOT / "sources.json").read_text())
    validate(data)
    with np.load(FIT, allow_pickle=False) as original:
        model = {k: original[k] for k in original if k != "blend"}
    return data, model


def cross(seed):
    a, b = pair(seed)
    noun = seed["quantity_item"]
    count = reader.NUM[noun.split()[0]]
    aux = "was" if count == 1 else "were"
    for neg in (False, True):
        for base, past in (("send", "sent"), ("deliver", "delivered")):
            verb = "did not " + base if neg else past
            yield "active", f"{a} {verb} {noun} to {b}.", a, neg, count
            copula = aux + (" not" if neg else "")
            yield (
                "passive",
                f"{noun.capitalize()} {copula} {past} to {b} by {a}.",
                a,
                neg,
                count,
            )
        for base, past in (("receive", "received"), ("get", "got")):
            verb = "did not " + base if neg else past
            yield "receipt", f"{b} {verb} {noun} from {a}.", a, neg, count


def rounded(values):
    return np.asarray(values).round(9).tolist()


def evidence(table, prediction):
    """Deduplicate native and projected offsets by the actual numeric evidence."""
    if not prediction["options"]:
        return None
    entry = {
        k: rounded(prediction[k])
        for k in (
            "native_first",
            "native_delta",
            "lens_first",
            "lens_delta",
            "ridge",
            "occupancy",
        )
    }
    key = reader.sha(entry)[:16]
    require(table.setdefault(key, entry) == entry, "evidence collision")
    return key


def matched(model, text):
    """Independent predictions for every grid value on identical ordered options."""
    runs = [reader.predict(model, text, b) for b in GRID]
    menus = [[x["fact"] for x in r["options"]] for r in runs]
    require(menus[0] == menus[1] == menus[2], "menu changed")
    return runs


def select(losses):
    return GRID[min(range(len(GRID)), key=lambda i: (losses[i], -GRID[i]))]


def calibrate(seeds, model):
    require(len(seeds) >= 30, "insufficient clusters")
    trace, evidence_table, group_losses, structures = {}, {}, [], Counter()
    for seed in seeds:
        trials = []
        seen = Counter()
        for family, text, actor, neg, count in cross(seed):
            seen[family] += 1
            runs = matched(model, text)
            z = reader.slots(text)
            code = reader.encode(z)
            structures[hashlib.sha256(code.tobytes()).hexdigest()[:16]] += 1
            if z is None:
                loss = np.full(3, 3.0)
            else:
                signed = (
                    2
                    * np.array(
                        [z["names"][0] == actor, neg, z["count"] == count], float
                    )
                    - 1
                )
                loss = np.sum(
                    (np.array([r["margin"] for r in runs]) - signed) ** 2, axis=1
                )
            trials.append(
                (family, reader.sha(text)[:16], evidence(evidence_table, runs[0]), loss)
            )
        require(
            seen == {"active": 4, "passive": 4, "receipt": 4}, "construction balance"
        )
        trace[seed["source"]] = [[f, h, k, rounded(l)] for f, h, k, l in trials]
        group_losses.append(np.mean([l for *_, l in trials], axis=0))
    losses = np.array(group_losses)
    choice = select(losses.mean(0))
    loo = [select(np.delete(losses, i, axis=0).mean(0)) for i in range(len(losses))]
    return {
        "code": sha(Path(__file__)),
        "inputs": {path.name: value for path, value in LOCK.items()},
        "grid": GRID,
        "choice": choice,
        "loss": rounded(losses.mean(0)),
        "prefix": {n: select(losses[:n].mean(0)) for n in (1, 5, 10, 20)},
        "leave_one_out": loo,
        "structures": dict(structures),
        "decisions": trace,
        "evidence": evidence_table,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--fit", action="store_true", help="write first-time calibration receipt"
    )
    args = parser.parse_args()
    data, model = inputs()
    fit = calibrate(data["calibration"], model)
    record("fit.json", fit, args.fit)
    print({k: fit[k] for k in ("grid", "loss", "choice", "prefix", "leave_one_out")})
    print(len(fit["structures"]), "distinct calibration structures")


if __name__ == "__main__":
    main()
