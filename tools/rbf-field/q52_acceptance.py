"""Exercise both shipping CLI policies on every mixed pool and both return passes."""

import hashlib
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from coverage_audit import claim
from q48_data import digest, save
from q48_model import load
from q52_data import SPLIT, N, block
from q52_freeze import raw
from q52_model import D, Reader
from ssm_cli import NearestReader, run


def evidence(i, j, x, probes, events, states):
    """Build a record solely from the held-out source, independently of the guess."""
    text, t, *_ = probes[j]
    state = states[t // 2] if t >= 0 else "unknown"
    claims = []
    if state == "yes":
        claims = [claim(events[t])]
    elif state == "conflict":
        claims = [claim(events[t]), claim(events[t ^ 1])]
    elif text.startswith("It is false"):
        claims = [claim(events[0], True)]
    return {
        "source": f"test-{i}-{j}",
        "vector_sha256": hashlib.sha256(x.tobytes()).hexdigest(),
        "claims": claims,
    }


def acceptance(root):
    assert __debug__
    root = Path(root)
    seal = load(root / "blind.json")
    assert digest(root / "blind.json") == digest(D / "blind.json")
    weights = root / "reader.npz"
    assert digest(weights) == load(D / "fit.json")["weights"]
    reader = Reader(weights)
    policies = [("nearest", NearestReader(reader)), ("selector", reader)]
    receipts = load(root / "receipts.json")
    retry = load(root / "retry.json")
    groups = load(root / "groups.json")
    assert len(groups) == retry["messages"]
    changed = {(i, u): s for i, u, key, _, s, *_ in retry["changes"] if key == "shrink"}
    returns = {}
    for j in range(0, len(groups), 240):
        f = root / f"return{j}.f32"
        assert [digest(f.with_suffix(".json")), digest(f)] == retry["hashes"][str(j)]
        for (i, u, old, new), text, row in zip(
            groups[j : j + 240],
            load(f.with_suffix(".json")),
            np.fromfile(f, "<f4").reshape(-1, 1024),
            strict=True,
        ):
            returns[i, u] = (text, row, [old, new])
    out = {
        "sha256": {
            name: digest(Path(__file__).with_name(name))
            for name in (
                "ssm_cli.py",
                "ssm_text.py",
                "q52_model.py",
                "q52_acceptance.py",
            )
        }
    }
    out["sha256"].update(
        {
            name: digest(root / name)
            for name in [
                "blind.json",
                "reader.npz",
                "retry.json",
                "receipts.json",
                "groups.json",
            ]
        }
    )
    seen = set()
    for panel, (tag, start, stop) in enumerate(
        [("primary", 0, SPLIT), ("replication", SPLIT, N)]
    ):
        report = load(root / (tag + ".json"))
        assert all(digest(root / name) == v for name, v in report["digests"].items())
        sums = [Counter(), Counter()]
        for i in range(start, stop):
            texts, pools, events, state, ids, probes = block(i)
            assert texts == load(root / f"{i}.json")
            pool = pools["mixed"]
            assert len(pool) == 16
            path = root / f"{i}.blind"
            assert seal["blocks"][str(i)] == [
                digest(root / f"pair{i - i % 2}.f32"),
                digest(path),
            ]
            blind = load(path)
            z = raw(root, i)
            payload = {
                "events": [list(events[u]) for u in ids[::2]],
                "bank": z[:100].reshape(5, 20, 1024),
            }
            batch = {
                **payload,
                "vectors": [z[100 + j] for j in pool],
                "budget": 8,
                "fallback": [blind["ranks"]["old"][j] for j in pool],
            }
            for a, (arm, model) in enumerate(policies):
                total = sums[a]
                selected = run("acquire", batch, model)
                assert selected["slots"] == [blind["slots"][arm][j] for j in pool]
                checks = [pool[idx] for idx in selected["checks"]]
                assert checks == blind["plans"]["mixed"][arm]
                log = receipts[i][f"mixed/{arm}/{arm}"]
                assert checks == [entry[0] for entry in log]
                for j in pool:
                    proposal = run("propose", {**payload, "vector": z[100 + j]}, model)
                    slot = proposal["slot"]
                    assert slot == blind["slots"][arm][j] and "text" not in proposal
                    t = probes[j][1]
                    total["proposals"] += 1
                    if t >= 0 and state[t // 2] == "yes":
                        total["eligible"] += 1
                        total["oriented"] += int(slot >= 0 and ids[slot] == t)
                for j, u, reply, _ in log:
                    x = z[100 + j]
                    source = evidence(i, j, x, probes, events, state)
                    proof = run(
                        "verify", {**payload, "vector": x, "evidence": source}, model
                    )
                    assert proof["slot"] == u and proof["status"] == (
                        "verified" if reply == "yes" else reply
                    )
                    total["checks"] += 1
                    if reply != "yes":
                        assert "text" not in proof
                        continue
                    emitted, y, flags = returns[i, u]
                    assert flags[a] and proof["text"] == emitted == texts[158 + u]
                    assert (i, u, a) not in seen
                    seen.add((i, u, a))
                    total["verified"] += 1
                    first = blind["read"]["shrink"][u]
                    for key, row, expected in [
                        ("sealed", z[158 + u], first),
                        ("second", y, changed.get((i, u), first)),
                    ]:
                        read = run("readback", {**payload, "vector": row}, model)
                        assert read["slot"] == expected
                        total[key] += int(read["slot"] == u)
        out[tag] = {}
        for a, (arm, _) in enumerate(policies):
            t = sums[a]
            expected = report["totals"]["mixed"][arm]
            for key in ["eligible", "oriented", "checks", "verified"]:
                assert t[key] == expected[key]
            assert (
                t["sealed"] == expected["shrink"]
                and t["second"] == retry["counts"][panel][a][1]
            )
            out[tag]["experimental" if a else "default"] = dict(t)
    assert seen == {
        (i, u, a) for i, u, *flags in groups for a, paid in enumerate(flags) if paid
    }
    return out


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Acceptance requires Python assertions enabled")
    directory = Path(sys.argv[1])
    save(directory / "acceptance.json", acceptance(directory))
