"""Q60 source-side scope and caption check for three bounded report grammars.

Read the transfer and its assertion span before looking at a generated caption.
The named-relative form attributes a proposition to the record. No judgment
authenticates the record, identifies a physical occurrence, or licenses mutex.
Paired assertions assume one reporting interval per clock in this exercise.
"""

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
from q59m_verify import NUM, VERBS

ACTOR = r"(?P<actor>[A-Z][a-z]+)"
TO = r"(?P<recipient>[A-Z][a-z]+)"
NEG = r"(?P<negative> not)?"
V = r"(?P<verb>[a-z]+)"
OBJ = r"(?P<number>[a-z]+|[0-9]+) (?P<item>[a-z]+)"
SUBJECT = OBJ.replace("[a-z]+|", "[A-Z][a-z]+|")
CLOCKS = (
    ("before noon", r"The gate was(?P<context> not)? open\.", False),
    ("since dawn", r"The sensor is(?P<context> not)? active\.", True),
    ("after lunch", r"The alarm was(?P<context> not)? loud\.", False),
)


def patterns():
    # The first field distinguishes the base form after "did" from a participle.
    for clock, background, preposed in CLOCKS:
        if clock == "after lunch":
            leader = "The record names "
            active = (
                f"{ACTOR} as the person who did{NEG} {V} {OBJ} to {TO}",
                f"{TO} as the person to whom {ACTOR} did{NEG} {V} {OBJ}",
            )
            passive = (
                f"{ACTOR} as the person by whom {OBJ} were{NEG} {V} to {TO}",
                f"{TO} as the person to whom {OBJ} were{NEG} {V} by {ACTOR}",
            )
        else:
            leader = ""
            aux = "has" if preposed else "did"
            passive_aux = f"have{NEG} been" if preposed else f"were{NEG}"
            active = (
                f"{ACTOR} {aux}{NEG} {V} {OBJ} to {TO}",
                f"To {TO}, {ACTOR} {aux}{NEG} {V} {OBJ}",
            )
            passive = (
                f"{SUBJECT} {passive_aux} {V} by {ACTOR} to {TO}",
                f"{SUBJECT} {passive_aux} {V} to {TO} by {ACTOR}",
            )
        for j, clause in enumerate((*active, *passive)):
            span = rf"(?P<assertion>{leader}{clause} (?P<clock>{clock})\.)"
            bg = f"(?P<background>{background})"
            yield (
                (j < 2 and not preposed),
                re.compile(f"{bg} {span}" if preposed else f"{span} {bg}"),
            )


FORMS = tuple(patterns())


def read(text):
    if not isinstance(text, str) or len(text) > 180:
        return None
    for base, pattern in FORMS:
        m = pattern.fullmatch(text)
        if not m:
            continue
        a, b = m["actor"], m["recipient"]
        v = m["verb"] if base else VERBS.get(m["verb"])
        n = NUM.get(m["number"].lower())
        if (
            a == b
            or a not in PEOPLE
            or b not in PEOPLE
            or v not in VERBS.values()
            or n is None
            or m["item"] not in ITEMS
        ):
            return None
        return {
            "frame": {
                "actor": a,
                "recipient": b,
                "verb": v,
                "item": m["item"],
                "count": n,
                "negative": bool(m["negative"]),
            },
            "clock": m["clock"],
            "background_negative": bool(m["context"]),
            "digest": digest(text),
            "spans": {
                k: list(m.span(k)) for k, u in m.groupdict().items() if u is not None
            },
        }
    return None


def parse_source(text):
    r = read(text)
    return r["frame"] if r else None


@lru_cache(maxsize=16384)
def caption(text):
    return parse(text)


def judge(premise, claim, *, captions=None):
    a, b = read(premise), read(claim)
    if not a or not b or a["clock"] != b["clock"]:
        return None
    if captions is not None:
        if not isinstance(captions, (list, tuple)) or len(captions) != 2:
            return None
        if any(
            not isinstance(c, str) or caption(c) != r["frame"]
            for c, r in zip(captions, (a, b), strict=True)
        ):
            return None
    return {
        "records": [a, b],
        "captions": list(captions) if captions is not None else None,
        "prediction": solve([a["frame"]], b["frame"])["prediction"],
    }


def replay(receipt, premise, claim):
    return isinstance(receipt, dict) and receipt == judge(
        premise, claim, captions=receipt.get("captions")
    )


def toggle_background(text, record):
    start, end = record["spans"]["background"]
    background = text[start:end]
    changed = re.sub(
        r"( is| was)( not)? ", lambda m: m[1] + (" " if m[2] else " not "), background
    )
    return text[:start] + changed + text[end:]


def pairs_for(texts, records):
    index = {t: i for i, t in enumerate(texts)}
    pairs = []
    for j, r in enumerate(records):
        if "negative" not in r["spans"]:
            continue
        a, b = r["spans"]["negative"]
        text = texts[j][:a] + texts[j][b:]
        if text not in index:
            raise ValueError("missing polarity partner")
        pairs.append((index[text], j))
    if sorted(i for pair in pairs for i in pair) != list(range(len(texts))):
        raise ValueError("unpaired record")
    return pairs


def controls(texts, records, pairs):
    counts = Counter()
    for t, r in zip(texts, records, strict=True):
        u = toggle_background(t, r)
        counts["background_edit_preserved_frame"] += (
            u != t and parse_source(u) == r["frame"]
        )
        counts["global_not_correct"] += (" not " in t) == r["frame"]["negative"]
        counts["parity_correct"] += bool(t.count(" not ") % 2) == r["frame"]["negative"]
        counts["local_equals_global_after_edit"] += (" not " in u) == r["frame"][
            "negative"
        ]
        counts["unrelated_negation_rows"] += r["background_negative"]
    for i, j in pairs:
        a, b = texts[i], texts[j]
        r = records[j]
        proof = judge(a, b)
        counts["matched_contradiction"] += proof[
            "prediction"
        ] == "contradicted" and replay(proof, a, b)
        counts["reverse_query"] += judge(b, a)["prediction"] == "contradicted"
        counts["global_both_correct"] += " not " not in a and " not " in b
        counts["together_inconsistent"] += (
            solve([records[i]["frame"], r["frame"]], r["frame"])["prediction"]
            == "inconsistent"
        )
        counts["missing_deferred"] += sum(
            judge(*pair) is None for pair in ((a, None), (None, b))
        )
        counts["quoted_deferred"] += judge(a, f'"{b}"') is None
        counts["clock_edit_deferred"] += (
            judge(a, b.replace(r["clock"], "during the night")) is None
        )
        counts["deletion_rejected"] += not replay(proof, a, a)
        unrelated = toggle_background(b, r)
        counts["changed_text_replay_rejected"] += not replay(proof, a, unrelated)
        counts["new_source_still_contradicts"] += (
            judge(a, unrelated)["prediction"] == "contradicted"
        )
        f = r["frame"]
        rev = (
            b.replace(f["actor"], "@")
            .replace(f["recipient"], f["actor"])
            .replace("@", f["recipient"])
        )
        counts["swap_unknown"] += judge(a, rev)["prediction"] == "unknown"
        counts["swap_replay_rejected"] += not replay(proof, a, rev)
        # Switch only the predicate, preserving auxiliary morphology.
        l, h = r["spans"]["verb"]
        replacement = (
            ("sell" if f["verb"] == "mail" else "mail")
            if b[l:h] in VERBS.values()
            else ("sold" if f["verb"] == "mail" else "mailed")
        )
        other = b[:l] + replacement + b[h:]
        counts["predicate_unknown"] += judge(a, other)["prediction"] == "unknown"
        counts["predicate_replay_rejected"] += not replay(proof, a, other)
    return dict(counts)


def score(texts, records, pairs, chosen):
    predicted = list(map(caption, chosen))
    accepted = [f == r["frame"] for r, f in zip(records, predicted, strict=True)]
    stats = Counter(accepted=sum(accepted), deferred=len(texts) - sum(accepted))
    for i, j in pairs:
        raw = bool(
            predicted[i]
            and predicted[j]
            and solve([predicted[i]], predicted[j])["prediction"] == "contradicted"
        )
        proof = judge(texts[i], texts[j], captions=(chosen[i], chosen[j]))
        ok = bool(
            proof
            and proof["prediction"] == "contradicted"
            and replay(proof, texts[i], texts[j])
        )
        stats["raw_contradictions"] += raw
        stats["unsupported_raw_contradictions"] += raw and not ok
        stats["verified_contradictions"] += ok
        stats["wrong_deliveries"] += proof is not None and not ok
        stats["deferred_pairs"] += proof is None
        stats["verified_with_background_denial"] += (
            ok and records[i]["background_negative"]
        )
    return dict(stats)


def evaluate(folder):
    folder = Path(folder)

    def data(name):
        return json.loads((folder / (name + ".json")).read_text())

    rows, menu, choices, received = map(data, ("panel", "menu", "selected", "received"))
    texts = [r["text"] for r in rows]
    keys = list(map(digest, texts))
    if (
        not keys
        or len(set(keys)) != len(keys)
        or set(keys) != set(menu)
        or set(keys) != set(choices)
    ):
        raise ValueError("incomplete source coverage")
    readers = sorted(choices[keys[0]])
    if not readers or any(
        sorted(choices[k]) != readers or not set(choices[k].values()).issubset(menu[k])
        for k in keys
    ):
        raise ValueError("inconsistent menu or reader")
    records = list(map(read, texts))
    if not all(records):
        raise ValueError("unsupported panel source")
    pairs = pairs_for(texts, records)
    out = {
        "rows": len(rows),
        "pairs": len(pairs),
        "source": controls(texts, records, pairs),
        "readers": {},
    }
    # Only this counter inspects the gold frame. Checks run on source strings.
    out["source"]["full_frames"] = sum(
        r["frame"] == row["gold"] for r, row in zip(records, rows, strict=True)
    )
    for name, width in (("frozen", 9), ("expanded", None)):
        offered = [
            next((s for s in menu[k][:width] if caption(s) == r["frame"]), None)
            for k, r in zip(keys, records, strict=True)
        ]
        out[name] = score(texts, records, pairs, offered)
    for reader in readers:
        selected = [choices[k][reader] for k in keys]
        returned = [received[s]["text"] for s in selected]
        out["readers"][reader] = {
            "selected": score(texts, records, pairs, selected),
            "returned": score(texts, records, pairs, returned),
        }
    return out


if __name__ == "__main__":
    print(json.dumps(evaluate(Path(sys.argv[1])), indent=2, sort_keys=True))
