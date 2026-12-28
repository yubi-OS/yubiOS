"""Rebuild from the private raw capture and fixed Q56 kit in a temporary directory.

Run OPENBLAS_NUM_THREADS=1 python tools/rbf-field/nexus_raw.py raw weights
Exact cache and rank receipts intentionally require compatible numerics.
"""

import shutil
import sys
import tempfile
from pathlib import Path

import torch
from nexus_blind import finish, inputs, propose, rank
from nexus_capture import capture, delivered, join
from nexus_direct import verify as direct
from nexus_field import digest, load
from nexus_projection import verify as projection
from nexus_replay import DEFAULT, check, compare, require


def run(source, weights, root):
    torch.set_num_threads(1)
    for p in source.glob("*.f32"):
        shutil.copyfile(p, root / p.name)
    for name in ("panel.json", "panel-audit.json"):
        shutil.copyfile(DEFAULT / name, root / name)
    inputs(root / "panel.json", root)
    propose(weights, root)
    require(
        digest(root / "lists.json") == digest(DEFAULT / "lists.json"), "proposal drift"
    )
    rank(weights, root)
    require(digest(root / "rank.json") == digest(DEFAULT / "rank.json"), "rank drift")
    capture(root, weights)
    finish(weights, root)
    join(root)
    delivered(root)
    for name in (
        "observations",
        "capture",
        "return-lock",
        "received",
        "selected",
        "rows",
        "delivery",
    ):
        require(
            digest(root / (name + ".json")) == digest(DEFAULT / (name + ".json")),
            name + " changed",
        )
    compare(direct(root), load(DEFAULT / "direct.json"), "full-coordinate field")
    compare(
        projection(root, weights),
        load(DEFAULT / "projection.json"),
        "sphere projection",
    )
    print(
        "Matched frozen lists, inference, hashes, direct geometry, 11,264 signs and delivery."
    )
    check(DEFAULT)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        run(Path(sys.argv[1]), Path(sys.argv[2]), Path(folder))
