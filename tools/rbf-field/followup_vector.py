"""OMN-273 custodian. Keep the strict and supplied candidate streams separate."""

import argparse
import hashlib
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

import numpy as np
from isolation_panel import ROOT, write
from isolation_run import canonical, committed
from ssm_partitions import HELD_OUT, digest, read, require

OUT = ROOT.parents[1] / "followup/vector"
CLOUD = ROOT / "cloud"
WORKER = Path(__file__).with_name("followup_vector_worker.py")
BANKS = ("strict", "supplied")
POLICIES = ("cosine", "ridge", "permuted")
PREFIX = "For the record: "
STREAMS = ("train", "train-return", "supplied-return")
LOCK = "c3d7ed32f9bca74f7946299e61c05e74f28aa14261deb694eb49ebed465e7a4e"


# Only two output dicts changed to literals for lint after the predictions were sealed.
# Keep the original commitment and pin the replay implementation separately.
REPLAY_WORKER = "ebe917527a8c1ee4b8142c46fea9a1f518651cbcb648433eb3c7d38af30c9e27"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def raw_hash(x):
    return sha(x.tobytes())


def bits(row, frame):
    a, b = (row["text"].index(frame[k]) for k in ("actor", "recipient"))
    return [
        1 if flag else -1
        for flag in (a < b, not frame["negative"], frame["count"] == 1)
    ]


def load_arrays(path):
    with np.load(path, allow_pickle=False) as f:
        return dict(f)


def compact():
    """Pack original captured float32 streams only when all bytes round trip."""
    packed = {}
    for k, n in zip(STREAMS, (320, 320, 36), strict=True):
        raw = (OUT / (k + ".f32")).read_bytes()
        x = np.frombuffer(raw, "<f4").reshape(n, 1024)
        small = x.astype("<f2")
        packed[k] = small if small.astype("<f4").tobytes() == raw else x
    with (OUT / "embeddings.npz").open("xb") as stream:
        np.savez_compressed(stream, **packed)


def packets():
    m, g, registration = committed()
    rows = m["train"]
    tests = [r for s in HELD_OUT for r in m[s]]
    texts = [r["text"] for r in rows]
    captions = read(CLOUD / "returns.json")
    require([r["text"] for r in tests] == read(CLOUD / "queries.json"), "query order")
    source = {
        "train": texts,
        "train-return": [PREFIX + t for t in texts],
        "supplied-return": [PREFIX + t for t in captions],
        "queries": [r["text"] for r in tests],
        "supplied": captions,
    }
    streams = {
        k: v.astype("<f4") for k, v in load_arrays(OUT / "embeddings.npz").items()
    }
    require(set(streams) == set(STREAMS), "missing or extra stream")
    for k, path in (("queries", "queries.f32"), ("supplied", "returns.f32")):
        streams[k] = np.fromfile(CLOUD / path, "<f4").reshape(-1, 1024)
    hashes = {}
    for k, x in streams.items():
        require(x.shape == (len(source[k]), 1024), "shape")
        require(
            np.all(np.isfinite(x)) and (np.linalg.norm(x, axis=1) > 0).all(),
            "invalid vectors",
        )
        hashes[k] = {
            "rows": len(x),
            "text_list_sha256": digest(source[k]),
            "float32_sha256": raw_hash(x),
        }
    require(
        len({raw_hash(x) for ar in streams.values() for x in ar})
        == sum(len(x) for x in streams.values()),
        "reused vectors",
    )
    order = sorted(range(len(captions)), key=lambda i: raw_hash(streams["supplied"][i]))
    trained = [r["id"] for r in rows]
    variants = sorted({r["variant"] for r in rows})
    packet = {
        "train": streams["train"],
        "signs": np.array([bits(r, g[r["id"]]) for r in rows], dtype=np.int8),
        "groups": np.array([variants.index(r["variant"]) for r in rows], dtype=np.int8),
    }
    # Restrict the historical stage permissions. Drop calibration from every actual dependency.
    stages = {
        k: digest(trained)
        for k, allowed in m["stages"].items()
        if allowed[: len(rows)] == trained
    }
    require(set(stages) == set(m["stages"]), "disallowed dependency")
    lock = {
        "registration": digest(registration),
        "plan": sha((OUT / "PLAN.md").read_bytes()),
        "worker": sha(WORKER.read_bytes()),
        "development_ids": trained,
        "stage_train_id_hash": stages,
        "overlap": registration["assignments"]["overlap"],
        "reserved_calibration": len(m["calibration"]),
        "train_packet": {k: raw_hash(x) for k, x in packet.items()},
        "streams": hashes,
        "encoder": "@cf/baai/bge-m3",
        "supplied_bank_order": order,
        "transductive_bank": "supplied",
        "evaluation_ids": [r["id"] for r in tests],
    }
    banks = {
        "strict": (streams["train"], streams["train-return"]),
        "supplied": (streams["supplied"][order], streams["supplied-return"][order]),
    }
    return lock, packet, streams["queries"], banks


def checked():
    lock, packet, queries, banks = packets()
    original = read(OUT / "lock.json")
    require(digest(original) == LOCK, "original OMN-273 registration drift")
    require(lock == {**original, "worker": REPLAY_WORKER}, "OMN-273 replay drift")
    return packet, queries, banks


def worker(command, **packet):
    """Each call gets a new directory and a strictly numerical packet."""
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        shutil.copyfile(WORKER, d / "numeric.py")
        np.savez(d / "packet.npz", **packet)
        subprocess.run(
            [sys.executable, "-I", "-B", "numeric.py", command],
            cwd=d,
            check=True,
            env={
                "OPENBLAS_NUM_THREADS": "1",
                "OMP_NUM_THREADS": "1",
                "MKL_NUM_THREADS": "1",
            },
        )
        result = load_arrays(d / "result.npz")
    reads = {k: str(result.pop("read_" + k)) for k in packet}
    require(reads == {k: raw_hash(v) for k, v in packet.items()}, "worker intake")
    return result, reads


def fit():
    packet, _, _ = checked()
    model, log = worker("fit", **packet)
    return model, {"registration": LOCK, "fit_read": log}


def export_fit():
    model, log = fit()
    with (OUT / "fit.npz").open("xb") as f:
        np.savez_compressed(f, **model)
    log["model"] = sha((OUT / "fit.npz").read_bytes())
    write(OUT / "fit.json", log)


def verify_arrays(expected, actual):
    require(set(expected) == set(actual), "array inventory")
    for k, x in expected.items():
        y = actual[k]
        require(x.shape == y.shape and x.dtype == y.dtype, "array shape or type")
        if x.dtype.kind == "f":
            np.testing.assert_allclose(x, y, rtol=1e-9, atol=1e-9, equal_nan=False)
        else:
            np.testing.assert_array_equal(x, y)


def model_inputs():
    log = read(OUT / "fit.json")
    require(log["model"] == sha((OUT / "fit.npz").read_bytes()), "model checksum")
    require(
        log["registration"] == LOCK
        and log["fit_read"] == read(OUT / "lock.json")["train_packet"],
        "model lineage",
    )
    return {
        k: v
        for k, v in load_arrays(OUT / "fit.npz").items()
        if k in ("weights", "bias", "majority", "threshold")
    }


def predict():
    _, queries, banks = checked()
    model = model_inputs()
    evidence, log = {}, {}
    for arm, (keys, feedback) in banks.items():
        direct, dlog = worker("predict", queries=queries, bank=keys, **model)
        used = np.unique(direct["choice"])
        # Only the selected captions' vectors cross into a new process. No row IDs.
        returned, rlog = worker("predict", queries=feedback[used], bank=keys, **model)
        log[arm] = {"direct": dlog, "return": rlog}
        evidence[arm + "_used"] = used
        for stage, data in (("direct", direct), ("return", returned)):
            evidence.update({arm + "_" + stage + "_" + k: v for k, v in data.items()})
    return evidence, log


def export_choices():
    evidence, log = predict()
    with (OUT / "choices.npz").open("xb") as f:
        np.savez_compressed(f, **evidence)
    write(
        OUT / "choices.json",
        {"reads": log, "archive": sha((OUT / "choices.npz").read_bytes())},
    )


def frame_banks(m, g):
    """Scoring only. Recover external IDs and semantics after sealing the choices."""
    from isolation_audit import texts

    require(texts() == read(CLOUD / "returns.json"), "archive surface mismatch")
    supplied = []
    for r in read(ROOT / "choices.json"):
        f = canonical(r["direct"]["choice"])
        supplied.extend((f, {**f, "actor": f["recipient"], "recipient": f["actor"]}))
    return {
        "strict": [g[r["id"]] for r in m["train"]],
        "supplied": [
            supplied[i] for i in read(OUT / "lock.json")["supplied_bank_order"]
        ],
    }


def outcomes(arm, evidence, index, screen, method):
    """Index return vectors only after both independent reads are frozen."""
    if screen and not evidence[arm + "_direct_eligible"][index]:
        return None, None
    selected = int(evidence[arm + "_direct_choice"][index, method])
    used = evidence[arm + "_used"]
    pos = int(np.searchsorted(used, selected))
    require(pos < len(used) and used[pos] == selected, "missing return")
    if screen and not evidence[arm + "_return_eligible"][pos]:
        return selected, None
    return selected, int(evidence[arm + "_return_choice"][pos, method])


def event(gold, frames, pair, base):
    def frame(index):
        if index is None:
            return None
        require(0 <= index < len(frames), "foreign index")
        return frames[index]

    d, r = map(frame, pair)
    bd, br = map(frame, base)
    ok = d == gold
    hit = r == gold
    faithful = d is not None and d == r
    return {
        "rows": 1,
        "supported": int(gold in frames),
        "unsupported": int(gold not in frames),
        "selected": int(ok),
        "withheld": int(d is None),
        "return_withheld": int(d is not None and r is None),
        "correct": int(hit),
        "wrong": int(r is not None and not hit),
        "faithful": int(faithful),
        "faithful_correct": int(ok and faithful),
        "accidental": int(hit and not ok),
        "lost": int(ok and not hit),
        "unsupported_wrong": int(gold not in frames and r is not None),
        "unsupported_withheld": int(gold not in frames and r is None),
        "direct_repairs": int(ok and bd != gold),
        "direct_harms": int(not ok and bd == gold),
        "return_repairs": int(hit and br != gold),
        "return_harms": int(not hit and br == gold),
    }


def recount(evidence):
    m, g, _ = committed()
    frame = frame_banks(m, g)
    n = sum(len(m[s]) for s in HELD_OUT)
    for arm in BANKS:
        require(
            evidence[arm + "_direct_choice"].shape == (n, len(POLICIES)),
            "incomplete choices",
        )
    probes = evidence["strict_direct_probes"]
    np.testing.assert_array_equal(probes, evidence["supplied_direct_probes"])
    by = {}
    i = 0
    for split in HELD_OUT:
        for row in m[split]:
            gold = g[row["id"]]
            y = np.array(bits(row, gold))
            for j, policy in enumerate(POLICIES):
                ok = (probes[i, j] >= 0) == (y > 0)
                pkey = "majority" if j == 0 else policy
                for s in (split, "all"):
                    stats = by.setdefault(s, {})
                    stats.setdefault("probe_" + pkey, Counter()).update(
                        rows=1,
                        order=int(ok[0]),
                        polarity=int(ok[1]),
                        single=int(ok[2]),
                        joint=int(ok.all()),
                    )
                for arm in BANKS:
                    for screen in (False, True):
                        pair = outcomes(arm, evidence, i, screen, j)
                        base = outcomes(arm, evidence, i, screen, 0)
                        name = arm + "_" + policy + ("_screen" if screen else "")
                        t = event(gold, frame[arm], pair, base)
                        for s in (split, "all"):
                            by[s].setdefault(name, Counter()).update(t)
            i += 1
    return by


def saved_choices():
    data = read(OUT / "choices.json")
    require(data["archive"] == sha((OUT / "choices.npz").read_bytes()), "choice drift")
    return load_arrays(OUT / "choices.npz"), data["reads"]


def verify():
    fit_model, fit_log = fit()
    verify_arrays(load_arrays(OUT / "fit.npz"), fit_model)
    require(fit_log["fit_read"] == read(OUT / "fit.json")["fit_read"], "fit packet")
    stored, receipts = saved_choices()
    fresh, log = predict()
    require(receipts == log, "prediction read logs")
    verify_arrays(stored, fresh)
    stats = recount(stored)
    require(stats == read(OUT / "scores.json"), "outcome drift")
    return stats


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("fit", "predict", "score", "verify"))
    args = parser.parse_args()
    if args.action == "fit":
        export_fit()
    elif args.action == "predict":
        export_choices()
    else:
        if args.action == "score":
            checked()
            require(not (OUT / "scores.json").exists(), "scores already exist")
            stats = recount(saved_choices()[0])
            write(OUT / "scores.json", stats)
        else:
            stats = verify()
        for split, r in stats.items():
            print(
                split,
                "ridge fields",
                dict(r["probe_ridge"]),
                "strict withheld",
                r["strict_cosine_screen"]["withheld"],
                "supplied faithful correct",
                [r["supplied_" + p]["faithful_correct"] for p in POLICIES],
            )
