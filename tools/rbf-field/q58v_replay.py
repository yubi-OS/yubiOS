"""Compare eleven public Q58 validation artifacts from a clean offline replay."""

import json
import sys
from pathlib import Path

import q58v_followup
import q58v_partitions
import q58v_worlds
from q53_data import sha
from q58v_blind import decide, propose
from q58v_data import D, stage
from q58v_measure import measure


def compare(root, *tags):
    for tag in tags:
        name = tag + ".json"
        if sha(root / name) != sha(D / name):
            raise ValueError(f"validation replay drift in {name}")
        print("Matched", name)


def replay(weights, root):
    for name, reference in [
        ("worlds", q58v_worlds.score),
        ("partitions", q58v_partitions.report),
    ]:
        # worlds.json in the vector workspace holds the latent report annotations.
        checks = root / "independent"
        checks.mkdir(exist_ok=True)
        (checks / (name + ".json")).write_text(
            json.dumps(reference(), indent=2, sort_keys=True) + "\n"
        )
        compare(checks, name)
    stage(root)
    compare(root, "design")
    propose(weights, root)
    compare(root, "lists")
    decide(weights, root)
    compare(root, "rank", "seal", "reread-plan")
    measure(weights, root)
    compare(root, "crossed-probes", "matched-probes", "results")
    q58v_followup.score(root)
    compare(root, "followup")
    print("All validation artifacts matched.")


if __name__ == "__main__":
    replay(*map(Path, sys.argv[1:]))
