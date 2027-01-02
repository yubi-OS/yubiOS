"""Local FAMuS test intake and partial-label role audit. No model or network."""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from q55_frames import ITEMS, PEOPLE
from q67_prose import ROLES

REVISION = "9a9c891269238fb7dd8e7b3a5ea31df3ed69465e"
TEST = "30d80ba5c63159252e22ec0390a5d547f3843825d23444161d82a2e5ab6e7e12"
DEV = "d70534535277018dce6be533ef5e630ba74832cc04fc3c34c193ca8cc0464749"
SIDES = ("report", "source")
FIELDS = ("actor", "recipient", "item")


def _rows(path, checksum):
    data = Path(path).read_bytes()
    if hashlib.sha256(data).hexdigest() != checksum:
        raise ValueError("wrong FAMuS split or bytes")
    return [json.loads(line) for line in data.splitlines() if line.strip()]


def _documents(rows):
    for i, row in enumerate(rows):
        for side in SIDES:
            yield f"famus-{i:03d}-{side}", row[side + "_dict"]["doctext"]


def load(path):
    """Yield in released row order with the report followed by its paired source."""
    return [{"id": key, "text": text} for key, text in _documents(_rows(path, TEST))]


def _normalize(text):
    return " ".join(text.casefold().split())


def intake(test, dev):
    """Check both splits before release to inference. No external calls."""
    t, d = _rows(test, TEST), _rows(dev, DEV)
    old = {s for _, s in _documents(d)}
    old_normalized = {_normalize(s) for s in old}
    texts = [s for _, s in _documents(t)]
    return {
        "repo": "FACTSlab/FAMuS",
        "commit": REVISION,
        "test_sha256": TEST,
        "dev_sha256": DEV,
        "dev_pairs": len(d),
        "test_pairs": len(t),
        "test_documents": len(texts),
        "shared_instance_ids": len(
            {r["instance_id"] for r in t} & {r["instance_id"] for r in d}
        ),
        "exact_dev_matches": sum(s in old for s in texts),
        "normalized_dev_matches": sum(_normalize(s) in old_normalized for s in texts),
        "normalized_transfer_dev_matches": sum(
            _normalize(s) in old_normalized
            for _, s in _documents(r for r in t if r["frame"] in ROLES)
        ),
        "normalized_test_repeats": len(texts) - len({_normalize(s) for s in texts}),
    }


def _span(doc, m):
    """FAMuS end coordinates are inclusive. SSM end coordinates are exclusive."""
    word, a, b = m[:3]
    if not (0 <= a <= b < len(doc["doctext"]) and doc["doctext"][a : b + 1] == word):
        raise ValueError("annotation and source text disagree")
    return a, b + 1, _normalize(word)


def _accepted(doc, trace):
    accepted = []
    for t in trace:
        if t["scope"] != "asserted" or t["frame"] is None:
            continue
        a, b = t["span"]
        if not 0 <= a < b <= len(doc["doctext"]):
            raise ValueError("prediction outside document")
        fields = tuple(_normalize(t["frame"][k]) for k in FIELDS)
        if not all(fields):
            raise ValueError("incomplete predicted role fields")
        accepted.append((a, b, fields))
    return accepted


def _measure(doc, side, mapping, accepted):
    """Diagnostics for annotated roles only. Never pool roles across predictions."""
    evidence = [
        {_span(doc, m)[2] for m in doc["role_annotations"].get(key, [])}
        for key in mapping
    ]
    if side == "report":
        a, b, _ = _span(doc, doc["frame-trigger-span"])
        candidates = [
            fields for start, end, fields in accepted if start <= a and end >= b
        ]
    else:
        # No corresponding trigger span exists on the source side.
        candidates = [fields for _, _, fields in accepted]
    matches = [
        tuple(word in spans for word, spans in zip(f, evidence, strict=True))
        for f in candidates
    ]
    count = Counter(
        documents=1,
        with_assertion=int(bool(accepted)),
        with_eligible_output=int(bool(candidates)),
        labeled_roles=sum(bool(s) for s in evidence),
        best_same_output_role_hits=max((sum(m) for m in matches), default=0),
        labeled_directions=int(all(evidence[:2])),
        direction_hits=int(any(all(m[:2]) for m in matches)),
        labeled_triples=int(all(evidence)),
        triple_hits=int(any(all(m) for m in matches)),
    )
    inventories = (PEOPLE, PEOPLE, ITEMS)
    representable = [
        bool(spans & {_normalize(w) for w in vocabulary})
        for spans, vocabulary in zip(evidence, inventories, strict=True)
    ]
    count["q55_roles_in_inventory"] = sum(representable)
    count["q55_directions_in_inventory"] = int(all(representable[:2]))
    count["q55_triples_in_inventory"] = int(all(representable))
    for j, field in enumerate(FIELDS):
        count["labeled_" + field] = int(bool(evidence[j]))
        count[field + "_hit"] = int(any(m[j] for m in matches))
    return count


def _score(rows, traces):
    counts = {s: Counter() for s in SIDES}
    transfer = {s: Counter() for s in SIDES}
    total = expert = 0
    if len(traces) != len(rows) * 2:
        raise ValueError("one trace per report and per source required")
    for i, row in enumerate(rows):
        mapping = ROLES.get(row["frame"])
        if mapping:
            total += 1
            expert += int(row["bool_platinum"])
        for j, side in enumerate(SIDES):
            doc = row[side + "_dict"]
            predicted = traces[2 * i + j]
            accepted = _accepted(doc, predicted)
            counts[side].update(
                documents=1,
                with_trace=int(bool(predicted)),
                with_assertion=int(bool(accepted)),
                assertions=len(accepted),
            )
            if side == "report":
                a, b, _ = _span(doc, doc["frame-trigger-span"])
                counts[side]["traced_trigger"] += int(
                    any(t["span"][0] <= a and t["span"][1] >= b for t in predicted)
                )
            if mapping:
                transfer[side].update(_measure(doc, side, mapping, accepted))
    return {
        "all": counts,
        "transfer_pairs": total,
        "transfer_expert_pairs": expert,
        "transfer": transfer,
    }


def score(path, traces):
    """Pass decisions in the same order as load. Never count silence as success."""
    return _score(_rows(path, TEST), traces)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("test", type=Path)
    parser.add_argument("dev", type=Path)
    parser.add_argument(
        "--traces", type=Path, help="local JSON list aligned with load(test)"
    )
    args = parser.parse_args()
    output = {"intake": intake(args.test, args.dev)}
    if args.traces:
        output["score"] = score(args.test, json.loads(args.traces.read_bytes()))
    print(json.dumps(output, indent=2, sort_keys=True))
