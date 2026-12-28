"""Q59 matched source audit. Parse both reports independently, retaining scope.

This finite grammar assumes asserted perfect-tense exact totals in one
shared reporting interval per matched tense and clock. Its negation
excludes that exact total only.
A caption alone has no clock and never supplies its own verification.
Source matching certifies what a supplied record says, not its authenticity.
"""

import itertools
import json
import re
import sys
from collections import Counter
from functools import lru_cache
from pathlib import Path

from q55_frames import ITEMS, PEOPLE
from q55_freeze import digest
from q55_logic import solve
from q55b_generate import parse

# Independent finite lexicon and syntax. The scorer supplies only strings.
VERBS = {
    "given": "give",
    "sold": "sell",
    "sent": "send",
    "shown": "show",
    "lent": "lend",
    "mailed": "mail",
}
WORDS = [
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
]
NUM = {word: i for i, word in enumerate(WORDS, 2)}
NUM.update({str(i): i for i in range(2, 12)})
CLOCK = (
    r" since (?P<clock>the (?:market opened|last rehearsal|snow stopped|bell rang|"
    r"library reopened|last meeting|parade ended|lights came on))\."
)
A = r"(?P<actor>[A-Z][a-z]+)"
B = r"(?P<recipient>[A-Z][a-z]+)"
V = r"(?P<verb>[a-z]+)"
N = r"(?P<negative> not)?"
O = r"(?P<number>[a-z]+|[0-9]+) (?P<item>[a-z]+)"
START = O.replace("[a-z]+|", "[A-Z][a-z]+|")
PATTERNS = tuple(
    re.compile(clause + CLOCK)
    for clause in (
        f"{A} had{N} {V} {O} to {B}",
        f"To {B}, {A} had{N} {V} {O}",
        f"{START} had{N} been {V} by {A} to {B}",
        f"{START} had{N} been {V} to {B} by {A}",
        f"{A} is the person who has{N} {V} {O} to {B}",
        f"{B} is the person to whom {A} has{N} {V} {O}",
        f"{A} is the person by whom {O} have{N} been {V} to {B}",
        f"{B} is the person to whom {O} have{N} been {V} by {A}",
    )
)


def _read(text):
    if not isinstance(text, str) or len(text) > 160:
        return None
    for pattern in PATTERNS:
        m = pattern.fullmatch(text)
        if m is None:
            continue
        a, b = m["actor"], m["recipient"]
        v, count = VERBS.get(m["verb"]), NUM.get(m["number"].lower())
        if (
            a == b
            or a not in PEOPLE
            or b not in PEOPLE
            or v is None
            or count is None
            or m["item"] not in ITEMS
        ):
            continue
        return {
            "frame": {
                "actor": a,
                "recipient": b,
                "verb": v,
                "count": count,
                "item": m["item"],
                "negative": m["negative"] is not None,
            },
            "clock": m["clock"],
            "tense": "past" if " had " in text else "present",
            "digest": digest(text),
            "spans": {k: list(m.span(k)) for k in m.groupdict() if m[k] is not None},
        }
    return None


def parse_source(text):
    """Recover the six Q55 fields or decline an unsupported source sentence."""
    record = _read(text)
    return record["frame"] if record is not None else None


@lru_cache(maxsize=8192)
def _caption(text):
    return parse(text)


def judge(premise, claim, *, captions=None):
    """Omit captions for source-only reading, or supply both captions for verification."""
    records = [_read(premise), _read(claim)]
    if None in records or any(
        records[0][field] != records[1][field] for field in ("clock", "tense")
    ):
        return None
    frames = [r["frame"] for r in records]
    if captions is not None and (
        not isinstance(captions, (list, tuple))
        or len(captions) != 2
        or any(
            not isinstance(s, str) or _caption(s) != f
            for s, f in zip(captions, frames, strict=True)
        )
    ):
        return None
    result = solve([frames[0]], frames[1])
    return {
        "records": records,
        "prediction": result["prediction"],
        "captions": list(captions) if captions is not None else None,
    }


def replay(receipt, premise, claim):
    """Reparse the original spans and compare the complete result."""
    if not isinstance(receipt, dict):
        return False
    return receipt == judge(premise, claim, captions=receipt.get("captions"))


def _pairs(texts):
    # Pairing is an evaluation operation, never an input to parsing.
    index = {s: i for i, s in enumerate(texts)}
    pairs = [
        (index[s.replace(" not ", " ", 1)], i)
        for i, s in enumerate(texts)
        if s.count(" not ") == 1 and s.replace(" not ", " ", 1) in index
    ]
    if sorted(itertools.chain.from_iterable(pairs)) != list(range(len(texts))):
        raise ValueError("expected exactly one inserted not for each pair")
    return pairs


def _source_checks(texts, pairs):
    source = Counter()
    checks = Counter()
    for i, j in pairs:
        a, b = texts[i], texts[j]
        proof = judge(a, b)
        if proof is None:
            raise ValueError("unsupported source pair")
        source["contradictions"] += proof["prediction"] == "contradicted"
        source["reverse_order_contradictions"] += (
            judge(b, a)["prediction"] == "contradicted"
        )
        source["replays"] += replay(proof, a, b)
        source["inconsistent_together"] += (
            solve([parse_source(a), parse_source(b)], parse_source(a))["prediction"]
            == "inconsistent"
        )
        changed = proof["records"][0]["clock"]
        other = "the bell rang" if changed != "the bell rang" else "the parade ended"
        stale = b.replace(changed, other)
        checks["missing_deferred"] += sum(
            judge(*p) is None for p in [(a, None), (None, b)]
        )
        checks["missing_replay_rejected"] += sum(
            not replay(proof, *p) for p in [(a, None), (None, b)]
        )
        checks["different_clock_deferred"] += judge(a, stale) is None
        checks["quoted_deferred"] += judge(a, f'"{b}"') is None
        checks["deleted_negation_replay_rejected"] += not replay(
            proof, a, b.replace(" not ", " ", 1)
        )
        f = proof["records"][0]["frame"]
        flipped = (
            b.replace(f["actor"], "@")
            .replace(f["recipient"], f["actor"])
            .replace("@", f["recipient"])
        )
        opposite = judge(a, flipped)
        checks["role_swap_unknown"] += (
            opposite is not None and opposite["prediction"] == "unknown"
        )
        checks["role_swap_replay_rejected"] += not replay(proof, a, flipped)
    return dict(source), dict(checks)


def _score(texts, frames, pairs, captions):
    candidates = [_caption(s) for s in captions]
    accepted = [
        x is not None and x == y for x, y in zip(candidates, frames, strict=True)
    ]
    out = Counter(
        verified=sum(accepted),
        mismatches=len(texts) - sum(accepted),
        verified_affirmative=sum(accepted[i] for i, _ in pairs),
        verified_negative=sum(accepted[j] for _, j in pairs),
    )
    for i, j in pairs:
        raw = (
            candidates[i] is not None
            and candidates[j] is not None
            and solve([candidates[i]], candidates[j])["prediction"] == "contradicted"
        )
        receipt = judge(texts[i], texts[j], captions=(captions[i], captions[j]))
        out["raw_contradictions"] += raw
        out["unsupported_raw_contradictions"] += raw and receipt is None
        out["deferred"] += receipt is None
        out["verified_contradictions"] += (
            receipt is not None and receipt["prediction"] == "contradicted"
        )
        out["wrong_deliveries"] += (
            receipt is not None and receipt["prediction"] != "contradicted"
        )
        out["replayed"] += receipt is not None and replay(receipt, texts[i], texts[j])
    return dict(out)


def evaluate(folder):
    """Join locked caption choices by source digest. Labels score only source accuracy."""
    folder = Path(folder)

    def read(name):
        return json.loads((folder / (name + ".json")).read_text())

    rows, choices, received = map(read, ("panel", "selected", "received"))
    menu = (
        read("menu")
        if (folder / "menu.json").is_file()
        else {
            k: [o["text"] for o in v["options"]] for k, v in read("proposals").items()
        }
    )
    texts = [r["text"] for r in rows]
    keys = list(map(digest, texts))
    if (
        not keys
        or len(set(keys)) != len(keys)
        or set(keys) != set(menu)
        or set(keys) != set(choices)
    ):
        raise ValueError("source coverage")
    readers = sorted(choices[keys[0]])
    if not readers or any(sorted(choices[k]) != readers for k in keys):
        raise ValueError("reader coverage")
    pairs = _pairs(texts)
    frames = list(map(parse_source, texts))
    source, checks = _source_checks(texts, pairs)
    source["correct_frames"] = sum(
        f == r["gold"] for f, r in zip(frames, rows, strict=True)
    )
    approved = []
    for k, f in zip(keys, frames, strict=True):
        options = menu[k]
        if not set(choices[k].values()).issubset(options):
            raise ValueError("reader left frozen list")
        approved.append(next((s for s in options if _caption(s) == f), None))
    result = {}
    for reader in readers:
        selected = [choices[k][reader] for k in keys]
        returned = [received[s]["text"] for s in selected]
        result[reader] = {
            "selected": _score(texts, frames, pairs, selected),
            "returned": _score(texts, frames, pairs, returned),
        }
    return {
        "rows": len(texts),
        "pairs": len(pairs),
        "source": source,
        "interventions": checks,
        "all_list": _score(texts, frames, pairs, approved),
        "readers": result,
    }


if __name__ == "__main__":
    print(json.dumps(evaluate(sys.argv[1]), sort_keys=True, indent=2))
