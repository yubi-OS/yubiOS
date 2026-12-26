"""Secondary check after Q56. Complete the 32 singletons without altering any original row."""

import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from q53_data import HERE, load, save, sha
from q54_judgments import paired
from q55_data import batches, embeddings
from q55_frames import fact
from q55_freeze import digest
from q55_logic import solve
from q55b_generate import Generator, parse
from q56_acquire import fresh, options
from q56_lock import D, snapshot
from q56_rank import choose, verify_fit


def group(r):
    return tuple(sorted([r["actor"], r["recipient"]]))


def original():
    return load(HERE / "q56_blind.json")


def mirrors():
    source = defaultdict(list)
    for r in original():
        source[group(r)].append(r)
    rows = []
    for pair in source.values():
        if len(pair) == 1:
            r = pair[0]
            a, b = r["actor"], r["recipient"]
            text = r["text"].replace(a, "@").replace(b, a).replace("@", b)
            rows.append(
                {**r, "id": "swap-" + r["id"], "text": text, "actor": b, "recipient": a}
            )
    if len(rows) != 32 or len({r["text"] for r in rows + original()}) != 128:
        raise ValueError("incomplete contrast set")
    return rows


def prepare(root, dest, texts):
    for name, h in load(D / "history.json")["files"].items():
        if sha(root / name) != h:
            raise ValueError(name)
    src, meta = embeddings(dest, "mirror", texts)
    gen = Generator(root)
    proposals = {digest(t): gen.propose(src[t]) for t in texts}
    used = set(load(D / "history.json")["ordered_lists"]) | set(
        load(D / "new-lock.json")["ordered_lists"]
    )
    if used & set(proposals):
        raise ValueError("reused inputs")
    path = dest / "mirror-proposals.json"
    save(path, proposals)
    items = options(proposals)
    batches(dest, "feedback", items)
    save(
        dest / "mirror-lock.json",
        {
            "sources": meta,
            "proposals": sha(path),
            "distinct_returns": len(items),
            "scope": "Secondary check after the primary readout. Exchange the two names on all 32 singleton cases. Two endpoints must recover their roles, then their complete facts. Keep original choices and all Q56 weights. No retuning or pooled independent replication claim.",
        },
    )


def rank(dest, texts):
    model = verify_fit(dest)
    src, meta = embeddings(dest, "mirror", texts)
    path = dest / "mirror-proposals.json"
    seal = load(D / "mirror-lock.json")
    if sha(path) != seal["proposals"] or meta != seal["sources"]:
        raise ValueError("changed mirror list")
    groups = load(path)
    cache, files = embeddings(dest, "feedback", options(groups))
    lock = snapshot(src, cache, groups)
    save(dest / "mirror-vectors.json", {"streams": lock, "files": files})
    indices = choose(model, src, cache, groups)
    save(dest / "mirror-choices.json", indices)


def analyze(dest):
    prior = load(D / "choices.json")
    src, _, groups, lock = fresh(dest)
    if lock != load(D / "new-lock.json") or set(groups) != set(map(digest, src)):
        raise ValueError("original validation changed")
    for f in ("mirror-choices.json", "mirror-vectors.json"):
        if sha(dest / f) != sha(D / f):
            raise ValueError(f)
    extra = load(D / "mirror-choices.json")
    groups.update(load(dest / "mirror-proposals.json"))
    prior.update(extra)
    pairmap = defaultdict(list)
    added = mirrors()
    for r in original() + added:
        pairmap[group(r)].append(r)
    result = {}
    rows = []
    for part in ("original_pairs", "completed_pairs", "all"):
        flags = {}
        report = {}
        for arm in ("cosine", "q56", "no_voice"):
            counts = []
            for items in pairmap.values():
                r, s = items
                later = s["id"].startswith("swap-")
                if part != "all" and (part == "completed_pairs") != later:
                    continue
                right = []
                predicted = []
                for target in items:
                    key = digest(target["text"])
                    selected = groups[key]["options"][prior[key][arm]]["text"]
                    f = parse(selected)
                    if not f:
                        raise ValueError("non-event in paired check")
                    predicted.append(f)
                    right.append(
                        [
                            all(f[k] == target[k] for k in ("actor", "recipient")),
                            f == fact(target),
                        ]
                    )
                a, b = predicted
                counts.append(
                    [
                        all(x[0] for x in right),
                        all(x[1] for x in right),
                        solve([a], b)["prediction"] == "unknown",
                        *right[1],
                    ]
                )
            bits = np.array(counts)
            flags[arm] = bits
            report[arm] = dict(
                zip(
                    [
                        "both_roles",
                        "both_frames",
                        "unknown",
                        "second_roles",
                        "second_frames",
                    ],
                    bits.sum(0).tolist(),
                    strict=True,
                )
            )
        report["pairs"] = len(bits)
        for j, name in enumerate(("role_change", "frame_change")):
            diff = flags["q56"][:, j].astype(int) - flags["cosine"][:, j]
            report[name] = {
                **paired(diff, np.arange(len(diff))),
                "fixed": int((diff > 0).sum()),
                "broken": int((diff < 0).sum()),
            }
        result[part] = report
    for target in added:
        key = digest(target["text"])
        texts = [o["text"] for o in groups[key]["options"]]
        rows.append(
            {
                **target,
                "options": texts,
                **{a: texts[prior[key][a]] for a in ("cosine", "q56")},
            }
        )
    save(dest / "pair-results.json", result)
    save(dest / "mirror-rows.json", rows)
    print(result["all"])


if __name__ == "__main__":
    cmd = sys.argv[1]
    root, dest = map(Path, sys.argv[2:])
    texts = sorted((r["text"] for r in mirrors()), key=digest)
    if cmd == "sources":
        batches(dest, "mirror", texts)
    elif cmd == "prepare":
        prepare(root, dest, texts)
    elif cmd == "select":
        rank(dest, texts)
    elif cmd == "score":
        analyze(dest)
    else:
        raise ValueError(cmd)
