"""OMN-259. Compare human span agreement with text-only proposals on two domains."""

import argparse
import gzip
import hashlib
import json
import tarfile
from collections import Counter, defaultdict
from pathlib import Path

import q65e_source
import q67e_partial
from q64b_panel import accepted
from q67_trace import ROOT
from q67_uds import agreement, ratio
from q67e_human import LIMIT, OUT, read_one, verify

FILES = {
    "orig": (
        "qasrl-v2.tar",
        "qasrl-v2/orig/test.jsonl.gz",
        "caba7a2d18584d6210b9a176ef6b4808d96f3d48194083dcb20db03697793e07",
    ),
    "gold": (
        "gs.tar",
        "qasrl-gs/test.jsonl.gz",
        "2fdbe4274141842cdb22efc04b6330e01455e843dd1a3d6c779bd799e7110eda",
    ),
}
DOMAINS = ("wikipedia", "wikinews")


def load(base):
    groups = defaultdict(dict)
    for kind, (name, member, expected) in FILES.items():
        path = base / name
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError("input drift")
        with tarfile.open(path) as archive, gzip.open(archive.extractfile(member)) as f:
            for line in f:
                row = json.loads(line)
                sid = row["sentenceId"]
                if sid.startswith("TQA:"):
                    continue
                prefix, domain, *_ = sid.split(":")
                if (
                    prefix != "Wiki1k"
                    or domain not in DOMAINS
                    or sid in groups[domain, kind]
                ):
                    raise ValueError("unexpected or duplicate source")
                groups[domain, kind][sid] = row
    return groups


def text(row):
    tokens = row["sentenceTokens"]
    if not all(w and len(w.split()) == 1 and w.strip() == w for w in tokens):
        raise ValueError("ambiguous token boundary")
    return " ".join(tokens)


def offsets(tokens):
    table = []
    i = 0
    for word in tokens:
        table.append((i, i + len(word)))
        i += len(word) + 1
    return table


def spans(judgment, positions):
    complete = set()
    for i, j in judgment.get("spans", []):
        if not (0 <= i < j <= len(positions)):
            raise ValueError("answer outside sentence")
        complete.add((positions[i][0], positions[j - 1][1]))
    if type(judgment["isValid"]) is not bool or bool(complete) != judgment["isValid"]:
        raise ValueError("answer and validity differ")
    return complete


def pair(question):
    authors = set(question["questionSources"])
    rows = [a for a in question["answerJudgments"] if a["sourceId"] not in authors]
    if len(rows) != 2 or rows[0]["sourceId"] == rows[1]["sourceId"]:
        return None
    return sorted(rows, key=lambda a: a["sourceId"])


def compare(left, right):
    same = len(left & right)
    return {
        "left": len(left),
        "right": len(right),
        "common": same,
        "share_left": ratio(same, len(left)),
        "share_right": ratio(same, len(right)),
        "f1": ratio(2 * same, len(left) + len(right)),
    }


def reference(v, kind, positions, c, validity, anchor_pairs):
    result = set()
    positive = [False, False]
    both = False
    for q in v["questionLabels"].values():
        c["questions"] += 1
        if kind == "gold":
            (consolidated,) = q["answerJudgments"]
            result.update(spans(consolidated, positions))
            continue
        judges = pair(q)
        if not judges:
            c["excluded_questions"] += 1
            continue
        both = True
        a, b = [spans(x, positions) for x in judges]
        positive[0] |= bool(a)
        positive[1] |= bool(b)
        validity.append((int(bool(a)), int(bool(b))))
        if a and b:
            c["both_valid"] += 1
            c["same_answer_set"] += int(a == b)
            c["some_shared_span"] += int(bool(a & b))
            c["first_spans"] += len(a)
            c["second_spans"] += len(b)
            c["shared_spans"] += len(a & b)
            result.update(a & b)
    if both:
        anchor_pairs.append(tuple(map(int, positive)))
    return result


def norm(t):
    return " ".join(t.casefold().split())


def audit(rows, kind, cache, fit):
    counts = Counter()
    articles = set()
    texts = set()
    checks = defaultdict(list)
    anchors = defaultdict(list)
    summary = {"all": Counter(), "seven": Counter()}
    references = {}
    predicted = set()
    for sid, row in rows.items():
        articles.add(sid.split(":")[2])
        s = text(row)
        texts.add(norm(s))
        trace, pending, mentions = cache[s]
        positions = offsets(row["sentenceTokens"])
        counts.update(
            sentences=1,
            fit_matches=int(norm(s) in fit),
            over_limit=int(len(s) > LIMIT),
            pending=int(pending),
            source_proposals=len(accepted(trace)),
        )
        for verb in row["verbEntries"].values():
            idx, stem = verb["verbIndex"], verb["verbInflectedForms"]["stem"]
            a, b = positions[idx]
            key = (sid, idx, stem)
            matched = [m for m in trace if m["span"][0] <= a < b <= m["span"][1]]
            for label, c in summary.items():
                if label == "seven" and stem not in q67e_partial.FORMS:
                    continue
                c.update(
                    anchors=1,
                    traced=int(bool(matched)),
                    accepted_lemma=int(
                        any(m["frame"]["verb"] == stem for m in accepted(matched))
                    ),
                )
                answers = reference(
                    verb, kind, positions, c, checks[label], anchors[label]
                )
                if label == "seven":
                    if key in references:
                        raise ValueError("duplicate predicate anchor")
                    references[key] = answers
                    entry = mentions.get((a, b, stem))
                    c["proposed_trigger"] += int(entry is not None)
                    if entry:
                        predicted.update(
                            (key, tuple(span)) for span in entry["role_spans"].values()
                        )
    counts.update(articles=len(articles), repeated_texts=len(rows) - len(texts))
    result = {"input": dict(counts)}
    for label, c in summary.items():
        r = dict(c)
        if kind == "orig":
            assert len(checks[label]) + c["excluded_questions"] == c["questions"]
            r["validity"] = agreement(checks[label])
            r["positive_predicates"] = agreement(anchors[label])
            t = r["positive_predicates"]["table"]
            r["positive_predicates"]["f1"] = ratio(
                2 * t[1][1], 2 * t[1][1] + t[0][1] + t[1][0]
            )
            r["span_f1_both_valid"] = ratio(
                2 * c["shared_spans"], c["first_spans"] + c["second_spans"]
            )
        result[label] = r
    ref = {(k, s) for k, sp in references.items() for s in sp}
    result["seven"]["span_recovery"] = compare(predicted, ref)
    result["seven"]["anchors_without_reference"] = sum(
        not r for r in references.values()
    )
    return result, references


def overlap(orig, gold, a, b):
    joint = orig.keys() & gold.keys()
    shared = {
        sid
        for sid in joint
        if orig[sid]["sentenceTokens"] == gold[sid]["sentenceTokens"]
    }
    eligible = {key for key in a.keys() & b.keys() if key[0] in shared}
    return {
        "shared_ids": len(joint),
        "same_tokens": len(shared),
        "shared_seven_anchors": len(eligible),
        "exact_span_overlap": compare(
            *({(k, s) for k in eligible for s in rows[k]} for rows in (a, b))
        ),
    }


def run(base):
    verify(ROOT.parents[2], OUT / "reader.sha256")
    data = load(base)
    model = q65e_source.fit()
    fit = {norm(s) for s in q65e_source.train_texts()}
    cache = {}
    for group in data.values():
        for row in group.values():
            s = text(row)
            if s not in cache:
                trace, pending = read_one(model, s) if len(s) <= LIMIT else ([], False)
                mentions = q67e_partial._index(s, q67e_partial.infer(s))
                cache[s] = trace, pending, mentions
    by_domain = {}
    for domain in DOMAINS:
        orig, gold = (data[domain, k] for k in FILES)
        a, ref_a = audit(orig, "orig", cache, fit)
        b, ref_b = audit(gold, "gold", cache, fit)
        by_domain[domain] = {
            "original": a,
            "consolidated": b,
            "overlap": overlap(orig, gold, ref_a, ref_b),
        }
    sets = [
        {norm(text(r)) for k in FILES for r in data[d, k].values()} for d in DOMAINS
    ]
    return {
        "distinct_inputs": len(cache),
        "shared_normalized_across_domains": len(sets[0] & sets[1]),
        "digests": {k: v[2] for k, v in FILES.items()},
        "domains": by_domain,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    print(
        json.dumps(run(p.parse_args().base), indent=2, sort_keys=True, allow_nan=False)
    )
