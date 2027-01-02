"""Q67e. Local external evaluation. No corpus text, examples or identifiers in output."""

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

import q65_events
import q65e_source
import q67e_propbank as pb
import q67e_roles as famus
from q55_frames import PAST
from q64b_panel import accepted
from q67_prose import conan
from q67_source import supplement
from q67_trace import ROOT

OUT = ROOT / "q67e"
STORIES = ("cardboard", "circle")
LIMIT = 4096


def verify(root, file):
    for line in file.read_text().splitlines():
        checksum, name = line.split("  ", 1)
        if hashlib.sha256((root / name).read_bytes()).hexdigest() != checksum:
            raise ValueError("input drift " + name)


def segments(text):
    """A separate sensitivity check. No token truncation and no cross-piece inference."""
    start = 0
    while start < len(text):
        end = min(start + LIMIT, len(text))
        if end < len(text):
            cut = max(text.rfind(sep, start, end) for sep in " \n\t")
            if cut <= start:
                raise ValueError("no legal whitespace boundary")
            end = cut + 1
        yield start, text[start:end]
        start = end


class Pending(Exception):
    """No external text, labels or unlicensed carrier sent to any service."""


class Local:
    def get(self, texts):
        raise Pending


def read_one(model, text):
    try:
        rec = q65_events.decode(text, model, None, Local(), q65e=True)
    except Pending:
        trace = q65e_source.infer(model, text)
        if not accepted(trace):
            raise ValueError("unexpected embedding")
        return trace, True
    if rec["events"] or rec["verified"]:
        raise ValueError("unsupported delivery")
    return rec["scope"], False


def predict(model, docs, training):
    result = {"direct": [], "window": [], "receipt": []}
    counts = Counter(documents=len(docs))
    for row in docs:
        s = row["text"]
        counts["source_fit_text_overlap"] += int(
            " ".join(s.casefold().split()) in training
        )
        valid = bool(s.strip()) and len(s) <= LIMIT
        counts["overlength"] += int(len(s) > LIMIT)
        counts["empty"] += int(not s.strip())
        counts["eligible"] += int(valid)
        trace, pending = read_one(model, s) if valid else ([], False)
        counts["pending"] += int(pending)
        counts["closed_no_event"] += int(valid and not pending)
        counts["observed_spans"] += len(trace)
        counts["accepted"] += len(accepted(trace))
        result["direct"].append(trace)
        alt = supplement(s, trace) if valid else []
        result["receipt"].append(alt)
        counts["receipt_changes"] += int(alt != trace)
        if valid:
            result["window"].append(trace)
        else:
            joined = []
            for start, part in segments(s):
                if not part.strip():
                    continue
                pred, wait = read_one(model, part)
                counts["additional_windows"] += 1
                counts["windows_pending"] += int(wait)
                for m in pred:
                    joined.append(dict(m, span=[start + v for v in m["span"]]))
            result["window"].append(joined)
        counts["window_accepted"] += len(accepted(result["window"][-1]))
        counts["window_spans"] += len(result["window"][-1])
    return result, counts


def story(path):
    text = path.read_text()
    groups = defaultdict(list)
    for line in text.splitlines():
        if line.strip():
            cols = line.split("\t")
            groups[tuple(cols[:2])].append(cols)
    docs = []
    for i, rows in enumerate(groups.values()):
        docs.append({"id": str(i), "text": " ".join(r[3] for r in rows)})
    return docs, list(groups.values())


def scope(tokens, traces):
    result = Counter()
    for rows, trace in zip(tokens, traces, strict=True):
        offs = 0
        for row in rows:
            a, b = offs, offs + len(row[3])
            offs = b + 1
            v = row[4].lower()
            if v not in PAST or not row[5].startswith("VB"):
                continue
            result["eligible_verbs"] += 1
            local = [m for m in trace if m["span"][0] <= a < b <= m["span"][1]]
            result["traced"] += int(bool(local))
            out = [m["frame"] for m in accepted(local) if m["frame"]["verb"] == v]
            neg = any(t["negative"] for t in out)
            mark = any(y != "_" for y in row[9::3])
            result["marked"] += int(mark)
            result["asserted_lemma"] += int(bool(out))
            result["marked_denied"] += int(neg and mark)
            result["unmarked_denied"] += int(neg and not mark)
    return result


def audit(model, training, docs, scorer):
    predicted, counts = predict(model, docs, training)
    data = {"intake": counts, "direct": scorer(predicted["direct"])}
    for alt in ("window", "receipt"):
        data[alt] = (
            "identical"
            if predicted[alt] == predicted["direct"]
            else scorer(predicted[alt])
        )
    return data


def run(prop, role, stories):
    verify(ROOT.parents[2], OUT / "reader.sha256")
    for line in (OUT / "external.sha256").read_text().splitlines():
        expected, name = line.split("  ", 1)
        path = (
            prop
            if name.endswith(".zip")
            else role
            if name.endswith(".jsonl")
            else stories
        ) / name
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError("external corpus drift " + name)
    model = q65e_source.fit()
    training = {" ".join(t.casefold().split()) for t in q65e_source.train_texts()}
    profile = q65e_source.receipt(model)
    old = json.loads((ROOT / "q67/prose/reader.json").read_bytes())["model"]
    for k, v in old.items():
        if k != "weights_sha256" and profile[k] != v:
            raise ValueError("source fit drift")
    result = {"model": profile}
    result["propbank"] = audit(
        model, training, pb.load(prop), lambda y: pb.score(prop, y)
    )
    test = role / "test.jsonl"
    result["famus"] = audit(
        model, training, famus.load(test), lambda y: famus.score(test, y)
    )
    result["famus"]["split"] = famus.intake(test, role / "dev.jsonl")
    for story_id in STORIES:
        path = stories / ("SEM-2012-SharedTask-CD-SCO-test-" + story_id + "-GOLD.txt")
        docs, rows = story(path)
        result[story_id] = audit(
            model, training, docs, lambda y, rows=rows: scope(rows, y)
        )
        control = conan(path.read_text())
        control.pop("upstream")
        result[story_id]["annotation_control"] = control
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("prop", "role", "stories"):
        p.add_argument(name, type=Path)
    args = p.parse_args()
    print(json.dumps(run(args.prop, args.role, args.stories), indent=2, sort_keys=True))
