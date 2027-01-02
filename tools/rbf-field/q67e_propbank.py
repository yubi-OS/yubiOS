"""Read the NLTK PropBank I / Penn Treebank sample locally. Emit only aggregate results."""

import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from zipfile import ZipFile

from q55_frames import ITEMS, PEOPLE

REVISION = "550b6625bcef1f2abff2ff770a5a0d272c9c6b2a"
FILES = {
    "propbank.zip": "320eee3cd06a15b5daac578d494ae109dc2414d9ea941bf9cc514796b6b1547a",
    "treebank.zip": "9da92d76c3666cfb6cddeaed0f7e86b344cce0f0928a286d439e555f19c37399",
}
FORMS = {
    "send": "send sends sending sent",
    "lend": "lend lends lending lent",
    "mail": "mail mails mailing mailed",
    "give": "give gives giving gave given",
    "sell": "sell sells selling sold",
    "show": "show shows showing showed shown",
    "receive": "receive receives receiving received",
}
FIELDS = ("actor", "recipient", "item")


def _sentences(data):
    """Retain empty PTB leaves for addresses. Exclude them from reader text."""
    leaves, stack = [], []
    for token in re.findall(r"\(|\)|[^()\s]+", data):
        if token == "(":
            stack.append([len(leaves), None, None])
        elif token == ")":
            stack.pop()[1] = len(leaves)
            if not stack:
                yield leaves
                leaves = []
        elif stack[-1][2] is None:
            stack[-1][2] = token
        else:
            leaves.append((token if stack[-1][2] != "-NONE-" else "", stack[::-1]))
    if leaves or stack:
        raise ValueError("incomplete tree")


def _surface(leaves):
    text, spans = "", []
    for word, _ in leaves:
        if not word:
            spans.append(None)
            continue
        text += " " if text else ""
        spans.append((len(text), len(text) + len(word)))
        text += word
    return text, spans


def _forms(leaves, pointer, prep):
    """Trace-chain alternatives use '*'. Concatenate the parts of a split argument."""
    variants = set()
    for group in pointer.split("*"):
        parts = []
        for address in group.split(","):
            index, height = map(int, address.split(":"))
            if index < 0 or height < 0:
                raise ValueError("negative address")
            a, b, _ = leaves[index][1][height]
            parts.extend(word.casefold() for word, _ in leaves[a:b] if word)
        if parts:
            variants.add(" ".join(parts))
            if len(parts) > 1 and parts[0] == prep:
                variants.add(" ".join(parts[1:]))
    return variants


def _target(leaves, spans, row):
    verb = row[4].split(".")[0]
    trigger = int(row[2])
    roles = {f: set() for f in FIELDS}
    # .01 frame definitions in propbank/frames/{verb}.xml.
    field = {"ARG0": "actor", "ARG1": "item", "ARG2": "recipient"}
    if verb == "receive":
        field["ARG0"], field["ARG2"] = "recipient", "actor"
    result = {
        "verb": verb,
        "negative_mark": any(x.endswith("-ARGM-NEG") for x in row[6:]),
    }
    try:
        if (
            leaves[trigger][0].casefold() not in FORMS[verb].split()
            or not spans[trigger]
        ):
            raise ValueError("predicate mismatch")
        for item in row[6:]:
            pointer, label, *extra = item.split("-")
            if label in field:
                roles[field[label]].update(
                    _forms(leaves, pointer, extra[0] if extra else None)
                )
    except (ValueError, IndexError):
        return dict(result, span=None, roles={f: set() for f in FIELDS})
    return dict(result, span=spans[trigger], roles=roles)


def _data(root):
    for filename, sha in FILES.items():
        if hashlib.sha256((Path(root) / filename).read_bytes()).hexdigest() != sha:
            raise ValueError("modified corpus: " + filename)
    selected = defaultdict(lambda: defaultdict(list))
    with (
        ZipFile(Path(root) / "propbank.zip") as annotations,
        ZipFile(Path(root) / "treebank.zip") as trees,
    ):
        names = {
            Path(n).name: n
            for n in trees.namelist()
            if n.startswith("treebank/combined/") and n.endswith(".mrg")
        }
        nontarget = 0
        for line in annotations.read("propbank/prop.txt").decode("ascii").splitlines():
            row = line.split()
            doc = Path(row[0]).name
            if doc not in names or row[4] not in {v + ".01" for v in FORMS}:
                continue
            if row[3] != "gold":
                nontarget += 1
                continue
            selected[doc][int(row[1])].append(row)
        records = []
        for doc, index in sorted(selected.items()):
            sentences = list(_sentences(trees.read(names[doc]).decode("ascii")))
            for number, labels in sorted(index.items()):
                # A bad address remains a miss rather than silently shrinking the denominator.
                leaves = sentences[number] if number < len(sentences) else []
                text, spans = _surface(leaves)
                targets = [_target(leaves, spans, r) for r in labels]
                records.append(({"id": f"{doc}-{number}", "text": text}, targets))
    return records, {
        "revision": REVISION,
        "sha256": FILES,
        "documents_in_sample": len(names),
        "documents_with_targets": len(selected),
        "sentences": len(records),
        "other_annotation_tags": nontarget,
        "gold_records": sum(len(ts) for _, ts in records),
        "distinct_predicates": sum(
            len({r[2] for r in rs}) for d in selected.values() for rs in d.values()
        ),
        "unresolved_records": sum(t["span"] is None for _, ts in records for t in ts),
    }


def load(root):
    """Inference receives each selected sentence once without argument or trigger labels."""
    return [row for row, _ in _data(root)[0]]


def intake(root):
    return _data(root)[1]


def _norm(value):
    return " ".join(str(value).casefold().split())


def _metrics(target, trace):
    roles = target["roles"]
    span = target["span"]
    overlapping = [
        t for t in trace if span and t["span"][0] <= span[0] and t["span"][1] >= span[1]
    ]
    accepted = [
        t["frame"] for t in overlapping if t["scope"] == "asserted" and t["frame"]
    ]
    matched = [f for f in accepted if f["verb"] == target["verb"]]
    hits = []
    for f in matched:
        hits.append(tuple(_norm(f[k]) in roles[k] for k in FIELDS))
    visible = [bool(roles[k]) for k in FIELDS]
    vocab = [
        bool(roles[k] & {_norm(v) for v in inventory})
        for k, inventory in zip(FIELDS, (PEOPLE, PEOPLE, ITEMS), strict=True)
    ]
    return {
        "gold_records": 1,
        "unresolved_records": int(span is None),
        "traced_trigger": int(bool(overlapping)),
        "asserted_at_trigger": int(bool(accepted)),
        "matching_lemma": int(bool(matched)),
        "negative_marks": int(target["negative_mark"]),
        "marked_negatives_recovered": int(
            target["negative_mark"] and any(f["negative"] for f in matched)
        ),
        "visible_roles": sum(visible),
        "visible_directions": int(all(visible[:2])),
        "visible_triples": int(all(visible)),
        "q55_roles_in_inventory": sum(vocab),
        "q55_directions_in_inventory": int(all(vocab[:2])),
        "q55_triples_in_inventory": int(all(vocab)),
        "best_same_output_role_hits": max((sum(h) for h in hits), default=0),
        "direction_hits": int(any(all(h[:2]) for h in hits)),
        "triple_hits": int(any(all(h) for h in hits)),
    }


def score(root, traces):
    """Match only at the primary verbal terminal. Coverage is per annotated proposition."""
    records, meta = _data(root)
    totals, by_verb, counts = Counter(), defaultdict(Counter), Counter()
    for (source, targets), trace in zip(records, traces, strict=True):
        for t in trace:
            a, b = t["span"]
            if not 0 <= a < b <= len(source["text"]):
                raise ValueError("trace span outside sentence")
        assertions = sum(t["scope"] == "asserted" and bool(t["frame"]) for t in trace)
        counts.update(
            sentences=1,
            with_trace=int(bool(trace)),
            with_assertion=int(bool(assertions)),
            assertions=assertions,
        )
        for t in targets:
            measures = _metrics(t, trace)
            totals.update(measures)
            by_verb[t["verb"]].update(measures)
    return {
        "intake": meta,
        "sentences": dict(counts),
        "targets": dict(totals),
        "by_verb": dict(by_verb),
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("--traces", type=Path)
    a = p.parse_args()
    output = (
        score(a.root, json.loads(a.traces.read_bytes())) if a.traces else intake(a.root)
    )
    print(json.dumps(output, sort_keys=True, indent=2))
