"""Verify saved banks, refit on the reference split and compare every reading."""

from pathlib import Path
import argparse, json, shutil, tempfile
import numpy as np
from group_audit import ROOT, audit
from group_freeze import run as freeze, digest
from group_trace import run as trace
from group_transfer import run as transfer
from group_returns import run as returns
from review_bank import record


def compare(a, b, path):
    if isinstance(a, dict):
        assert a.keys() == b.keys(), path
        for k in a:
            compare(a[k], b[k], path + "/" + k)
    elif isinstance(a, list):
        assert len(a) == len(b), path
        for i, (x, y) in enumerate(zip(a, b, strict=True)):
            compare(x, y, path + "/" + str(i))
    elif type(a) == float:
        if not np.isclose(a, b, rtol=2e-5, atol=2e-6):
            raise ValueError((path, a, b))
    else:
        assert a == b, (path, a, b)


def replay(w):
    def get(k):
        return json.loads((ROOT / (k + ".json")).read_text())

    banks = {
        **get("fit")["banks"],
        **get("transfer")["banks"],
        "intervention": get("cross-return")["bank"],
    }
    for k, item in banks.items():
        if record(w / (k + ".json"), True) != item:
            raise ValueError("embedding mismatch " + k)
    for name, h in get("fit")["provenance"].items():
        if digest(w / name) != h:
            raise ValueError("memory mismatch " + name)
    with tempfile.TemporaryDirectory() as folder:
        d = Path(folder)
        freeze(w, d)
        trace(w, d)
        transfer(w, d)
        shutil.copyfile(ROOT / "cross-attention.json", d / "cross-attention.json")
        returns(w, d)
        for p in d.glob("*.json"):
            compare(get(p.stem), json.loads(p.read_text()), p.stem)
        compare(get("results"), audit(d), "results")
    print(
        "Verified",
        len(banks),
        "banks, fitted kernels, traces, decisions, emissions and return scores",
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("work", type=Path)
    replay(p.parse_args().work)
