"""Separate post-trial source audit, without changing either registered gate."""

import json
from collections import Counter, defaultdict
from pathlib import Path

import q65_caution
import q65_qualify
from q53_data import load, sha
from q64b_panel import accepted
from q65_panel import ROOT

CASES = Path(__file__).with_name("q65_scope_cases.json")


def inspect(model, text):
    a = q65_caution.infer(model, text)
    b = q65_qualify.infer(model, text)
    for old, new in zip(a, b, strict=True):
        evidence = new.get("limitation")
        if evidence is None:
            if new != old:
                raise ValueError("unexplained scope change")
            continue
        i, j = evidence["span"]
        if (
            not 0 <= i < j <= len(text)
            or text[i:j] != evidence["text"]
            or evidence["verified"]
            or new != dict(old, scope="defer", limitation=evidence)
        ):
            raise ValueError("invalid limitation trace")
    return a, b


def audit():
    model = q65_caution.fit()
    test = load(CASES)
    earlier = set()
    summary = {}
    for name, prefix in (("primary", ""), ("followup", "guarded-")):
        report = defaultdict(Counter)
        for r in load(ROOT / (prefix + "panel.json")):
            earlier.add(r["text"])
            a, b = inspect(model, r["text"])
            after = [m["frame"] for m in accepted(b)]
            before = [m["frame"] for m in accepted(a)]
            gold = r["facts"]
            c = report[r["type"]]
            c.update(
                n=1,
                original=int(before == gold),
                current=int(after == gold),
                changes=int(before != after),
                alarms=int(not gold and bool(after)),
            )
            for m in b:
                if "limitation" in m:
                    c[m["limitation"]["kind"]] += 1
                    c["retained_target"] += int(m["frame"] in gold)
        summary[name] = report
    if len({r["text"] for r in test} - earlier) != 24 or Counter(
        r["expect"] for r in test
    ) != {"asserted": 8, "qualified": 8, "probability": 8}:
        raise ValueError("scope fixture drift")
    confusion = defaultdict(Counter)
    for r in test:
        _, trace = inspect(model, r["text"])
        label = "other"
        if len(trace) == 1:
            m = trace[0]
            label = m.get("limitation", {}).get("kind", m["scope"])
        confusion[r["expect"]][label] += 1
    return {
        "case_sha256": sha(CASES),
        "retrospective": summary,
        "scope_only": confusion,
    }


def live(folder, weights):
    """Check the additional, post-trial CLI path on the same frozen private data."""
    from q55b_generate import Generator
    from q57_cache import stream
    from q61_run import Frozen
    from q65_events import decode
    from q65_qualify import infer

    g = Generator(weights)
    model = q65_caution.fit()
    data = {}
    for tag in ["source", "span", "keys", "extra"]:
        data.update(stream(folder, tag)[0])
    cache = Frozen(data)
    counts = Counter()
    for r in load(folder / "panel.json"):
        t = r["text"]
        result = decode(t, model, g, cache, qualified=True)
        fs = [
            e["selection"]["frame"] if e["selection"] else None
            for e in result["events"]
        ]
        a = [m["frame"] for m in accepted(infer(model, t))]
        if result["verified"] or result["evidence"]["verified"] or fs != a:
            raise ValueError("qualified reader drift")
        if [m["span"] for m in accepted(result["scope"])] != [
            e["span"] for e in result["events"]
        ]:
            raise ValueError("qualified source offsets changed")
        for m in result["scope"]:
            if "limitation" in m:
                i, j = m["limitation"]["span"]
                if m["scope"] != "defer" or m["limitation"]["text"] != t[i:j]:
                    raise ValueError("limitation lost")
                counts[m["limitation"]["kind"]] += 1
        if len(fs) == 2 and result["evidence"]["partitions"] != ["00", "01"]:
            raise ValueError("premature identity resolution")
        counts.update(
            reports=1,
            proposals=len(fs),
            false_alarms=int(not r["facts"] and any(fs)),
            exact=int(r["facts"] == fs),
            unverified=1,
        )
    return dict(counts)


if __name__ == "__main__":
    print(json.dumps(audit(), ensure_ascii=False, separators=(",", ":")))
