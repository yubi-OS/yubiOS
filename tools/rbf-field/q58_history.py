"""Post-seal sensitivity to repeated transfer content. No scoring inputs change.

Drop whole two-report scenarios from the *denominator* only. The stored Q56
and Q57 choices still faced every original neighbor, and every source policy
saw its original evidence. This is not a rerun on smaller search pools.
"""

import sys
from collections import Counter
from pathlib import Path

from q53_data import load, save, sha
from q55_data import panels
from q55_frames import FIELDS, reference, render
from q55_variants import examples
from q55b_reference import training
from q56_reference import references
from q57_data import generate, signature
from q57_ledger import _parse
from q57_ledger_bench import records
from q57_replica import stress
from q58_data import D
from q58_measure import counts


def literal(frame):
    return tuple(frame[k] for k in FIELDS)


class Inventory:
    def __init__(self):
        self.text = set()
        self.facts = set()
        self.keys = set()

    def add(self, text, frame=None):
        self.text.add(text)
        if frame is not None:
            self.facts.add(literal(frame))
            self.keys.add(signature(frame))

    def update(self, other):
        self.text.update(other.text)
        self.facts.update(other.facts)
        self.keys.update(other.keys)

    def overlap(self, rows):
        return {
            "exact_text": sum(r["text"] in self.text for r in rows),
            "exact_fact": sum(literal(r["gold"]) in self.facts for r in rows),
            "signature": sum(signature(r["gold"]) in self.keys for r in rows),
        }


def inventory():
    groups = {}
    fit = Inventory()
    for text, frame in (training() | references()).items():
        fit.add(text, frame)
    groups["Q55b_Q56_training"] = fit
    old = Inventory()
    for frame in reference():
        old.add(render(frame), frame)
    for text, frame in examples().items():
        old.add(text, frame)
    composed, phrases, prose = panels()
    for r in composed + phrases:
        old.add(r["text"], r)
    for r in prose:
        for key in ("claim", "support", "conflict", "missing"):
            old.add(r[key])
    for r in load(D.parent / "q55/replication-rows.json"):
        old.add(r["text"], r["gold"])
    groups["Q55_original_and_panels"] = old

    prior = Inventory()
    for name in ("q56/rows.json", "q56/mirror-rows.json", "q56v/rows.json"):
        for r in load(D.parent / name):
            prior.add(r["text"], r.get("gold", r))
    groups["Q56_panels"] = prior
    for wave, pools in generate().items():
        panel = Inventory()
        for pool in pools:
            for r in pool:
                panel.add(r["text"], r["gold"])
        groups["Q57_" + wave] = panel

    source = Inventory()
    for text in stress():
        source.add(text)
    for wave in (0, 1):
        for r in records(wave):
            for text in [*r["source"], r["claim"]]:
                frame, _ = _parse(text)
                source.add(text, None if "license" in frame else frame)
    groups["Q57_source_and_stress"] = source
    combined = Inventory()
    for panel in groups.values():
        combined.update(panel)
    groups["union"] = combined
    return groups


def score(facts, queries):
    if len(facts) != len(queries) or len(queries) % 2:
        raise ValueError("partial scenario")
    answers = {}
    for arm in ("trust", "drop", "winner", "list", "source"):
        scored = [(r["gold"], r["pred"][arm]) for r in queries]
        result = counts(scored)
        result.pop("confusion")
        reverse = counts(scored[1::2])
        for key in ("possible", "false_exclusions"):
            result["reverse_" + key] = reverse[key]
        answers[arm] = result
    return {
        "scenarios": len(queries) // 2,
        "families": dict(Counter(r["family"] for r in queries[::2])),
        "reports": len(facts),
        "available": sum(r["available"] for r in facts),
        "complete": {
            arm: sum(r[arm] == r["gold"] for r in facts)
            for arm in ("q56", "bare", "quarter", "full", "return")
        },
        "queries": answers,
    }


def sensitivity(root, wave, pools, questions, prior, results):
    for tag in ("facts", "traces"):
        path = root / f"{wave}-{tag}.json"
        if sha(path) != results["traces"][path.name]:
            raise ValueError("changed sealed findings")
    facts = load(root / f"{wave}-facts.json")
    traces = load(root / f"{wave}-traces.json")
    source = [r for pool in pools for r in pool]
    if any(
        row["gold"] != saved["gold"] for row, saved in zip(source, facts, strict=True)
    ):
        raise ValueError("report order changed")
    full = score(facts, [q for group in traces for q in group])
    expected = results[wave]
    if any(
        n != expected["facts"]["arms"][arm]["facts"]
        for arm, n in full["complete"].items()
    ):
        raise ValueError("full fact counts changed")
    for arm, stats in full["queries"].items():
        if any(
            stats[k] != expected["answers"][arm][k]
            for k in ("correct", "deferred", "false_exclusions")
        ):
            raise ValueError("full judgment counts changed")

    unseen, retained = [], []
    history = prior["union"]
    offset = 0
    for pool, requests, group in zip(pools, questions, traces, strict=True):
        if [s for pair in requests for s in pair["claims"]] != [
            r["query"] for r in group
        ]:
            raise ValueError("query order changed")
        for i, pair in enumerate(requests):
            idx = [
                j for j, row in enumerate(pool) if row["scenario"] == pair["scenario"]
            ]
            block = group[2 * i : 2 * i + 2]
            if len(idx) != 2 or any(r["source"]["records"] != idx for r in block):
                raise ValueError("bundle mismatch")
            if any(
                pool[j]["text"] in history.text
                or signature(pool[j]["gold"]) in history.keys
                for j in idx
            ):
                continue
            unseen.extend(facts[offset + j] for j in idx)
            retained.extend(block)
        offset += len(pool)
    return {
        "overlapping_reports": {k: p.overlap(source) for k, p in prior.items()},
        "full": full,
        "unseen": score(unseen, retained),
    }


def audit(root):
    seal = load(root / "seal.json")
    for tag in ("worlds", "questions"):
        if sha(root / (tag + ".json")) != seal[tag]:
            raise ValueError("changed source design")
    worlds = load(root / "worlds.json")
    questions = load(root / "questions.json")
    results = load(root / "results.json")
    prior = inventory()
    report = {
        "scope": "Retrospective transfer audit of Q55 and Q56 event references and panels, Q57 generated splits including pilot, source controls and stress. Prose and unsupported stress enter exact text only. Excludes external pretraining, generated captions and general language corpora.",
        "unit": "One report per row, including duplicates. Exact source string and ordered six-field fact are separate. Signature drops polarity and direction but retains unordered people, action, item and count. Group counts can overlap.",
        "selection": "Keep both reports and both queries only when neither report shares text or signature with the union. Filter after scoring with original neighbors and source bundles intact. No refitting. This conditional subset need not preserve family balance.",
        "inventory": {
            k: {"texts": len(p.text), "facts": len(p.facts), "signatures": len(p.keys)}
            for k, p in prior.items()
        },
    }
    for wave in ("test", "replica"):
        report[wave] = sensitivity(
            root, wave, worlds[wave], questions[wave], prior, results
        )
    return report


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    save(folder / "history.json", audit(folder))
