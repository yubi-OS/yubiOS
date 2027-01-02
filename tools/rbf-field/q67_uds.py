"""Audit paired raw UDS judgments. No event or dispute can be filled by the model."""

import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from zipfile import ZipFile

import q65e_source
from q55_frames import PAST
from q64b_panel import accepted
from q67_trace import ROOT
from q67e_human import LIMIT, OUT, read_one, verify

HASHES = {
    "en-ud-dev.conllu": "679dcc500e4a8a5cf13853928d5185580d087d4266a96069a1ee89c6116cfa27",
    "en-ud-test.conllu": "369f2b77ce7f625251aeedd7e362e1aa503f14b956fa5ece9cb1b51036394919",
    "factuality.zip": "982902da528d398b5bbaf1b37aa9794bfe805e5a587ce5a3250c33e4eba9cbfb",
    "protoroles.zip": "023e3e73961a4015041aa653a78b8ae324f7e934d99b8247dcae9518ad1bd633",
}
LEXICON = set(PAST) | {"receive"}


def ratio(n, d):
    return n / d if d else None


def agreement(pairs, width=2):
    """Cohen's statistic on the two columns, plus symmetric pooled marginals."""
    table = [[0] * width for _ in range(width)]
    for a, b in pairs:
        if not (0 <= a < width and 0 <= b < width):
            raise ValueError("rating outside scale")
        table[a][b] += 1
    n = sum(map(sum, table))
    same = sum(table[k][k] for k in range(width))
    rows, cols = list(map(sum, table)), list(map(sum, zip(*table, strict=True)))
    marginal = sum(a * b for a, b in zip(rows, cols, strict=True))
    pooled = sum((a + b) ** 2 for a, b in zip(rows, cols, strict=True))
    return {
        "table": table,
        "pairs": n,
        "disagreements": n - same,
        "raw": ratio(same, n),
        "kappa_columns": ratio(n * same - marginal, n * n - marginal),
        "kappa_pooled": ratio(4 * n * same - pooled, 4 * n * n - pooled),
    }


def ratings(row, space):
    # Column order is arbitrary but deterministic, independent of reported values.
    values, confidence = row["value"], row["confidence"]
    if values.keys() != confidence.keys() or len(values) not in (1, 2):
        raise ValueError("unpaired rating metadata")
    by_id = {}
    for label, value in values.items():
        match = re.fullmatch(space + r"-annotator-(\d+)", label)
        if not match or int(match[1]) in by_id:
            raise ValueError("invalid reviewer")
        by_id[int(match[1])] = (value, confidence[label])
    ids = tuple(sorted(by_id))
    return ids, tuple(by_id[i] for i in ids)


def sentences(path, split):
    for i, group in enumerate(
        path.read_text(encoding="utf-8").strip().split("\n\n"), 1
    ):
        forms, spans = [], []
        pos = 0
        for line in group.splitlines():
            if line.startswith("#"):
                continue
            idx, word, lemma, tag, *_ = line.split("\t")
            if int(idx) != len(forms) + 1:
                raise ValueError("unresolved UD token")
            forms.append(word)
            spans.append((pos, pos + len(word), lemma.casefold(), tag))
            pos += len(word) + 1
        yield f"ewt-{split}-{i}", (" ".join(forms), spans)


def anchor(key, sid, spans, edge):
    prefix = re.escape(sid) + "-semantics-"
    pat = prefix + r"(?:sub)?pred-([1-9]\d*)"
    if edge:
        pat += "%%" + prefix + r"arg-([1-9]\d*)"
    m = re.fullmatch(pat, key)
    if not m or max(map(int, m.groups())) > len(spans):
        raise ValueError("unresolved anchor")
    start, end, lemma, tag = spans[int(m[1]) - 1]
    if tag != "VERB":
        raise ValueError("unexpected predicate")
    return start, end, lemma


def joined(annotations, split, docs, edge=False):
    for sid, records in annotations.items():
        if sid.startswith(f"ewt-{split}-"):
            for key, entry in records.items():
                yield sid, anchor(key, sid, docs[sid][1], edge), entry


def factuality(records, traces):
    counts = Counter()
    fixed = defaultdict(list)
    for sid, (a, b, lemma), row in records:
        traces_here = [m for m in traces[sid] if m["span"][0] <= a < b <= m["span"][1]]
        counts["predicates"] += 1
        counts["traced"] += int(bool(traces_here))
        counts["asserted_same_lemma"] += int(
            any(m["frame"]["verb"] == lemma for m in accepted(traces_here))
        )
        ids, judgments = ratings(row["factuality"]["factual"], "factuality")
        if len(ids) == 1:
            counts["singleton"] += 1
            continue
        fixed[ids].append(tuple(v for v, _ in judgments))
    result = agreement(pair for group in fixed.values() for pair in group)
    matrix = result["table"]
    yes = 2 * matrix[1][1]
    result["positive_anchor_f1"] = ratio(yes, yes + result["disagreements"])
    result["distinct_pairs"] = len(fixed)
    if fixed:
        most = min(fixed, key=lambda k: (-len(fixed[k]), k))
        result["largest_fixed_pair"] = agreement(fixed[most])
    return {**counts, **result}


def roles(records):
    groups = defaultdict(list)
    for _, _, entry in records:
        for name, row in entry["protoroles"].items():
            _, judgments = ratings(row, "protoroles")
            groups[name].append(judgments)
    out = {}
    for name, judgments in groups.items():
        pairs = [j for j in judgments if len(j) == 2]
        out[name] = {
            "singleton": len(judgments) - len(pairs),
            "applicability": agreement((a[1], b[1]) for a, b in pairs),
            "both_applicable": agreement(
                ((a[0], b[0]) for a, b in pairs if a[1] and b[1]), 5
            ),
        }
    return out


def norm(s):
    return " ".join(s.casefold().split())


def run(folder):
    verify(ROOT.parents[2], OUT / "reader.sha256")
    for name, expected in HASHES.items():
        if hashlib.sha256((folder / name).read_bytes()).hexdigest() != expected:
            raise ValueError("unexpected UDS input " + name)
    model = q65e_source.fit()
    training = {norm(text) for text in q65e_source.train_texts()}
    data, traces, result = {}, {}, {"sha256": HASHES}
    for split in ("dev", "test"):
        docs = data[split] = dict(sentences(folder / f"en-ud-{split}.conllu", split))
        intake = Counter(sentences=len(docs))
        seen = set()
        for sid, (text, _) in docs.items():
            valid = 0 < len(text) <= LIMIT
            trace, pending = read_one(model, text) if valid else ([], False)
            traces[sid] = trace
            key = norm(text)
            intake["fit_overlap"] += int(key in training)
            intake["repeat"] += int(key in seen)
            intake["ineligible"] += int(not valid)
            intake["pending"] += int(pending)
            intake["with_trace"] += int(bool(trace))
            intake["only_deferred"] += int(bool(trace) and not accepted(trace))
            intake["source_frames"] += len(accepted(trace))
            seen.add(key)
        result[split] = {"intake": intake}
    dev, test = ({norm(d[0]) for d in docs.values()} for docs in data.values())
    result["shared_normalized_sentences"] = len(dev & test)

    # Join both sets of labels only after the last prediction.
    for space in ("factuality", "protoroles"):
        with ZipFile(folder / f"{space}.zip") as z:
            ann = json.loads(z.read(f"{space}.json"))["data"]
        for split, docs in data.items():
            rows = list(joined(ann, split, docs, edge=space == "protoroles"))
            relevant = [r for r in rows if r[1][2] in LEXICON]
            if space == "factuality":
                result[split]["all"] = factuality(rows, traces)
                result[split]["six_plus_receive"] = factuality(relevant, traces)
            else:
                result[split]["argument_edges"] = len(rows)
                result[split]["six_plus_receive_edges"] = len(relevant)
                result[split]["properties"] = roles(rows)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    print(
        json.dumps(
            run(parser.parse_args().folder), indent=2, sort_keys=True, allow_nan=False
        )
    )
