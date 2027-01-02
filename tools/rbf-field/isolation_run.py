"""Custodian runner for the isolated OMN-250 fit. The worker has a separate input API."""

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from isolation_panel import POST, ROOT, load_locked, packets, write
from ssm_partitions import HELD_OUT, blind_rows, digest, read, require, score

TOOLS = Path(__file__).parent
LOCK = "867c4319536e72bdef99519b21233f51939694b34af2902dc288b9ae25feae75"
FILES = ("isolation_reader.py", "ssm_codec.py", "vector_codec.py")
# Evaluation only. Modal auxiliaries, case, names and objects cannot supply missing attributes.
LEMMAS = {
    "sent": "send",
    "gave": "give",
    "given": "give",
    "received": "receive",
    "presented": "present",
}


def fingerprint(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def committed():
    m, g, l = load_locked()
    require(digest(l) == LOCK, "pre-fit commitment changed")
    return m, g, l


def worker(d, mode, rows):
    for f in FILES:
        shutil.copyfile(TOOLS / f, d / f)
    env = {
        "OPENBLAS_NUM_THREADS": "1",
        "MKL_NUM_THREADS": "1",
        "OMP_NUM_THREADS": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
        "LC_ALL": "C.UTF-8",
    }
    code = "import runpy,sys;sys.path.insert(0,'.');runpy.run_path('isolation_reader.py',run_name='__main__')"
    out = subprocess.run(
        [sys.executable, "-I", "-B", "-c", code, mode],
        env=env,
        cwd=d,
        input=json.dumps(rows).encode(),
        stdout=subprocess.PIPE,
        check=True,
    )
    return json.loads(out.stdout) if mode == "read" else None


def fit(d):
    m, g, l = committed()
    dev, receipt = packets(m, g, l)
    require(not (d / "fit.npz").exists(), "existing weights")
    worker(d, "fit", dev)
    log = read(d / "fit.json")
    for split, rows in dev.items():
        require(
            log[split] == l["release"][split]
            and log["consumed"][split] == [r["id"] for r in rows],
            "worker intake",
        )
    for stage, ids in m["stages"].items():
        consumed = log["consumed"]["train"] + (
            log["consumed"]["calibration"] if stage in POST else []
        )
        require(ids == consumed, "stage mismatch: " + stage)
    write(
        d / "receipt.json",
        {
            "registration": LOCK,
            "inputs": receipt,
            "locked_code": {f: fingerprint(d / f) for f in FILES},
            "fit": fingerprint(d / "fit.npz"),
            "log": digest(log),
        },
    )


def export_fit():
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        fit(d)
        for f in ["fit.npz", "fit.json", "receipt.json"]:
            with (ROOT / f).open("xb") as stream:
                stream.write((d / f).read_bytes())


def check_weights():
    r = read(ROOT / "receipt.json")
    require(
        r["registration"] == LOCK
        and r["fit"] == fingerprint(ROOT / "fit.npz")
        and r["log"] == digest(read(ROOT / "fit.json")),
        "weight receipt",
    )
    require(
        r["locked_code"] == {f: fingerprint(TOOLS / f) for f in FILES},
        "implementation drift",
    )
    return r


def refit():
    r = check_weights()
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        fit(d)
        fresh = read(d / "receipt.json")
        require(
            all(fresh[k] == r[k] for k in ["registration", "inputs", "locked_code"]),
            "provenance changed",
        )
        a, b = read(d / "fit.json"), read(ROOT / "fit.json")
        for k in ["losses", "power"]:
            np.testing.assert_allclose(a.pop(k), b.pop(k), atol=1e-9, rtol=1e-9)
        require(a == b, "refit metadata changed")
        with (
            np.load(d / "fit.npz", allow_pickle=False) as x,
            np.load(ROOT / "fit.npz", allow_pickle=False) as y,
        ):
            require(set(x.files) == set(y.files), "refit array inventory")
            for key in x:
                u, v = x[key], y[key]
                if key == "focus":
                    # Same span under arbitrary rotations inside repeated singular values.
                    u, v = u @ u.T, v @ v.T
                np.testing.assert_allclose(u, v, atol=1e-8, rtol=1e-8)
        print("refit verified; identical bytes:", r["fit"] == fresh["fit"])


def observations():
    m, _, l = committed()
    rows = [r for k in HELD_OUT for r in blind_rows(m, l["assignments"], k)]
    require(
        [r["text"] for r in rows] == read(ROOT / "cloud/queries.json"), "control order"
    )
    return rows


def predict(rows):
    check_weights()
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        shutil.copyfile(ROOT / "fit.npz", d / "fit.npz")
        result = worker(d, "read", [r["text"] for r in rows])
    require(
        all(
            x["direct"]["source"] == digest(r["text"])
            for r, x in zip(rows, result, strict=True)
        ),
        "input identity",
    )
    return result


def canonical(y):
    if y is None:
        return None
    return {**y, "verb": LEMMAS.get(y["verb"], y["verb"])}


def summary(m, l, g, split, rows, trace, control):
    ids = [r["id"] for r in rows]
    targets = {i: g[i] for i in ids}
    direct = {
        i: canonical(r["direct"]["choice"]) for i, r in zip(ids, trace, strict=True)
    }
    returned = {
        i: canonical(r["return"]["choice"]) if r["return"] else None
        for i, r in zip(ids, trace, strict=True)
    }

    def measure(a):
        return score(m, l["assignments"], split, targets, a)

    stats = {"direct": measure(direct), "returned": measure(returned)}
    for name in ("first", "returned"):
        stats["q65e_" + name] = measure(
            {i: r[name] for i, r in zip(ids, control, strict=True)}
        )
    stats["offered"] = sum(
        any(canonical(a["fact"]) == targets[i] for a in t["direct"]["options"])
        for i, t in zip(ids, trace, strict=True)
    )
    stats["faithful"] = sum(
        returned[i] is not None and returned[i] == direct[i] for i in ids
    )
    stats["faithful_wrong"] = sum(
        returned[i] is not None and returned[i] == direct[i] != targets[i] for i in ids
    )
    stats["lost"] = sum(direct[i] == targets[i] != returned[i] for i in ids)
    stats["fields"] = {
        k: sum(
            returned[i] is not None
            and all(returned[i][a] == targets[i][a] for a in fields)
            for i in ids
        )
        for k, fields in [
            ("direction", ["actor", "recipient"]),
            ("item", ["item"]),
            ("verb", ["verb"]),
            ("count", ["count"]),
            ("polarity", ["negative"]),
        ]
    }
    return stats


def recount(trace):
    rows = observations()
    m, g, l = committed()
    control = read(ROOT / "cloud/control.json")
    require(len(trace) == len(control) == len(rows), "missing outcome")
    stats = {}
    for s in HELD_OUT:
        ids = {r["id"] for r in m[s]}
        subset = [
            (r, t, c)
            for r, t, c in zip(rows, trace, control, strict=True)
            if r["id"] in ids
        ]
        stats[s] = summary(m, l, g, s, *zip(*subset, strict=True))
    return stats


def compare(a, b):
    if type(a) is float:
        require(type(b) is float and abs(a - b) < 1.0e-8, "continuous mismatch")
    elif type(a) is list:
        for x, y in zip(a, b, strict=True):
            compare(x, y)
    elif type(a) is dict:
        require(a.keys() == b.keys(), "field mismatch")
        for k in a:
            compare(a[k], b[k])
    else:
        require(a == b, "discrete mismatch")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("command", choices=("fit", "refit", "predict", "score", "verify"))
    args = p.parse_args()
    if args.command == "fit":
        export_fit()
    elif args.command == "refit":
        refit()
    elif args.command == "predict":
        require(not (ROOT / "choices.json").exists(), "choices sealed")
        write(ROOT / "choices.json", predict(observations()))
    else:
        trace = read(ROOT / "choices.json")
        if args.command == "verify":
            refit()
            compare(predict(observations()), trace)
        stats = recount(trace)
        if args.command == "score":
            require(not (ROOT / "scores.json").exists(), "scores sealed")
            write(ROOT / "scores.json", stats)
        else:
            require(stats == read(ROOT / "scores.json"), "score drift")
        for s, r in stats.items():
            print(
                s,
                r["offered"],
                r["direct"]["correct"],
                r["returned"]["correct"],
                r["faithful"],
                r["q65e_returned"]["correct"],
                r["fields"],
            )
