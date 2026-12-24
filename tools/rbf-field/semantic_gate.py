"""Explicit falsification rule. Unknown relations cannot earn recovery credit."""

from pathlib import Path
import json, sys
from ordered_reader import output
from integration_data import get


def vector(metrics):
    # Lower is better. Unresolved is a failure of verification, not necessarily a false assertion.
    def one(report):
        return (
            report.get("contradiction", 0) + report.get("conflict", 0),
            -report.get("supported", 0),
        )

    return (*one(metrics["cards"]["support"]), *one(metrics["new"]))


def decision(base, trial):
    b = vector(base)
    q = vector(trial)
    return dict(
        extraContradictions=(q[0] > b[0] or q[2] > b[2]),
        cardGain=b[1] - q[1],
        independentRoleGain=b[3] - q[3],
        qualifiesForFurtherStudy=q[0] <= b[0]
        and q[2] <= b[2]
        and q[1] < b[1]
        and q[3] < b[3],
    )


def audit(folder):
    def read(name):
        return json.loads((folder / (name + ".json")).read_text())

    M = read("metrics")
    meta = read("training")
    V = read("trials")
    arms = [
        "external0",
        "34245/adapt0",
        "34245/correct0",
        "34246/correct0",
        "34247/correct0",
        "initial",
        "feedback1",
        "feedback2",
        "feedback3",
    ]
    tests = {a: decision(M["Q39E"], M[a]) for a in arms}
    banks = [
        meta["banks"][k] for k in ["initial", "feedback1", "feedback2", "feedback3"]
    ]
    costs = dict(
        textsPerStep=[x["rows"] for x in banks],
        serviceBatches=sum((x["rows"] + 79) // 80 for x in banks),
        returnedBytes=sum(x["rows"] * 4096 for x in banks),
        draftsForTraining=meta["banks"]["draft"]["rows"],
    )
    assert V["verified"]["abstained"] == 24
    return dict(
        gates=tests,
        anyPass=any(r["qualifiesForFurtherStudy"] for r in tests.values()),
        cost=costs,
        proposedQuantitySupport=V["dense"]["anySupported"],
        trustedInput=V["verified"],
    )


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    output(folder / "decision.json", audit(folder))
