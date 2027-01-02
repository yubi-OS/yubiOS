"""Q67 synthetic scope cases and independent checks of public human annotations.

No runtime network access. Supply public corpora explicitly for the intake audit.
The generated labels only exercise development cases, never the human draws.
"""

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

from q55_frames import ITEMS, PAST, PEOPLE
from q66d_annotations import digest, validate

ROOT = Path(__file__).resolve().parents[2] / "papers/data/rbf-field/q67/prose"
LABEL = ("state", "events", "evidence", "alternatives")
FAMILIES = (
    "active",
    "item_passive",
    "recipient_first",
    "receipt",
    "proposal_first",
    "proposal_last",
    "background_denial",
    "new_name",
    "new_verb",
    "dated",
    "relative_day",
    "coordinated",
    "reciprocal",
    "reported",
    "planned",
    "question",
    "absence",
    "missing",
    "conflict",
    "ambiguous_actor",
)
# IDs identify pinned upstream public development files. No private prose is used.
SHERLOCK = {
    "repo": "csenge-szabo/Negation_Scope_Detection",
    "commit": "7d6c5592d6e7c568cabd76d2fde4a72ece97b969",
    "path": "data/raw_data/SEM-2012-SharedTask-CD-SCO-dev-09032012.txt",
    "blob": "33374a35c4709df9bb79f18c8dcb458602c84a87",
}
FAMUS = {
    "repo": "FACTSlab/FAMuS",
    "commit": "9a9c891269238fb7dd8e7b3a5ea31df3ed69465e",
    "path": "data/cross_doc_role_extraction/dev.jsonl",
    "blob": "9edae9e2062b7bfe13e258e6c5f1e97a09ddccc4",
}


def _row(collection, block, index):
    family = FAMILIES[index]
    offset = 0 if collection == "A" else 8
    who = PEOPLE[offset : offset + 8]
    a, b, c = (who[(block + i) % 8] for i in (0, 3, 5))
    if family == "new_name":
        a = "Florin" if collection == "A" else "Imani"
    day = f"2026-{offset + 3:02d}-{block + 9:02d}"
    subject = "a letter" if collection == "A" else "a shift report"
    item = ITEMS[block]
    other = ITEMS[(block + 1) % len(ITEMS)]
    n = block + 2
    slot = 4 if family == "proposal_last" else index
    verb = (
        "forward"
        if family == "new_verb"
        else ("send", "give", "mail", "lend", "sell")[(block + slot) % 5]
    )
    if family in {"receipt", "relative_day", "conflict", "coordinated", "reciprocal"}:
        verb = "send"
    past = PAST.get(verb, "forwarded")
    neg = (block + slot + offset // 8) % 2 == 1
    if family in {"receipt", "conflict", "coordinated", "reciprocal"}:
        neg = False
    action = "did not " + verb if neg else past
    participle = "given" if verb == "give" else past
    trail = ("not " if neg else "") + participle
    direct = f"{a} {action} {n} {item} to {b}."
    prop = f"{b} proposed sending {n + 1} {other} to {a}."
    context = f"In {subject}, the clerk wrote that "
    content = {
        "active": direct,
        "item_passive": f"{n} {item} were {trail} to {b} by {a}.",
        "recipient_first": f"{b} was {trail} {n} {item} by {a}.",
        "receipt": f"{b} received {n} {item} from {a}.",
        "proposal_first": prop + " " + direct,
        "proposal_last": direct + " " + prop,
        "background_denial": f"{c} did not count the {other}. " + direct,
        "new_name": direct,
        "new_verb": direct,
        "dated": f"On {day}, " + direct,
        "relative_day": "Yesterday, " + direct,
        "coordinated": f"{a} sent {n} {item} and {n + 1} {other} to {b}.",
        "reciprocal": direct + f" {b} sent {n + 1} {other} to {a}.",
        "reported": context + direct,
        "planned": f"{a} intends to {verb} {n} {item} to {b}.",
        "question": f"Did {a} {verb} {n} {item} to {b}?",
        "absence": f"No transfers of any kind occurred at the depot on {day}.",
        "missing": f"The depot opened its new entrance on {day}.",
        "conflict": f"Log X says {a} sent {n} {item} to {b}. "
        f"Log Y says {a} did not send {n} {item} to {b} on that same occasion.",
        "ambiguous_actor": f"Either {a} or {c} {past} {n} {item} to {b}.",
    }[family]
    if family not in {"active", "item_passive", "recipient_first", "receipt"}:
        if collection == "A":
            content = (
                "Hi team, here is my reply. "
                + content
                + " Please keep this with the correspondence."
            )
        else:
            content = "Shift handover. " + content + " The next shift has the ledger."
    state = {
        "reported": "reported",
        "planned": "planned",
        "question": "defer",
        "absence": "absence",
        "missing": "missing",
        "conflict": "conflict",
        "ambiguous_actor": "defer",
    }.get(family, "asserted")
    alternatives = {
        "question": ["occurred", "did not occur"],
        "conflict": ["Log X confirms", "Log Y denies"],
        "ambiguous_actor": [a, c],
    }.get(family, [])
    events = []
    if state in ("asserted", "conflict"):
        trigger = verb if neg else past
        if family in ("item_passive", "recipient_first"):
            trigger = participle
        if family == "receipt":
            # Keep the predicate as expressed. Receipt does not entail dispatch.
            trigger, verb = "received", "receive"
        start = content.index(" " + trigger + " ") + 1
        event = {
            "span": [start, start + len(trigger)],
            "identity": f"{start}.1",
            "owner": "Log X" if state == "conflict" else "narrator",
            "actor": a,
            "recipient": b,
            "verb": verb,
            "sense": "inbound" if verb == "receive" else "outbound",
            "item": item,
            "count": n,
            "negative": neg,
            "day": day
            if family == "dated"
            else ("unknown" if family == "relative_day" else None),
            "anchor": None,
            "scope": "event",
        }
        events.append(event)
        if family == "coordinated":
            events.append(dict(event, identity=f"{start}.2", item=other, count=n + 1))
        if family == "reciprocal":
            pos = content.rindex(" sent ") + 1
            events.append(
                dict(
                    event,
                    span=[pos, pos + 4],
                    identity=f"{pos}.1",
                    actor=b,
                    recipient=a,
                    item=other,
                    count=n + 1,
                )
            )
        if state == "conflict":
            pos = content.index(" send ") + 1
            events.append(
                dict(event, span=[pos, pos + 4], owner="Log Y", negative=True)
            )
    row = {
        "id": f"{collection}-{block:02d}-{family}",
        "text": content,
        "collection": collection,
        "cluster": f"{collection}-{block:02d}",
        "family": family,
        "origin": "synthetic",
        "state": state,
        "events": events,
        "evidence": [] if state == "missing" else [[0, len(content)]],
        "alternatives": alternatives,
    }
    validate(row, {k: row[k] for k in LABEL})
    return row


def panel():
    """Two lexical inventories, each with ten blocks of 20 matched stress cases."""
    return [
        _row(c, b, i) for c in "AB" for b in range(10) for i in range(len(FAMILIES))
    ]


def synthetic_summary():
    rows = panel()
    return {
        "purpose": "synthetic development only",
        "human_reviews": 0,
        "documents": len(rows),
        "unique_texts": len({r["text"] for r in rows}),
        "blocks": len({r["cluster"] for r in rows}),
        "families": Counter(r["family"] for r in rows),
        "state": Counter(r["state"] for r in rows),
        "asserted_events": sum(
            len(r["events"]) for r in rows if r["state"] == "asserted"
        ),
        "rows_sha256": digest(rows),
    }


# Predefined here as a diagnostic after inspecting frame names, not a holdout.
ROLES = {
    "Borrowing": ("Lender", "Borrower", "Theme"),
    "Lending": ("Lender", "Borrower", "Theme"),
    "Receiving": ("Donor", "Recipient", "Theme"),
    "Supply": ("Supplier", "Recipient", "Theme"),
    "Transfer": ("Donor", "Recipient", "Theme"),
    "Commerce_buy": ("Seller", "Buyer", "Goods"),
    "Commerce_sell": ("Seller", "Buyer", "Goods"),
}


def _check(path, manifest):
    data = Path(path).read_bytes()
    key = hashlib.sha1(b"blob %d\0" % len(data) + data, usedforsecurity=False)
    if key.hexdigest() != manifest["blob"]:
        raise ValueError(f"unrecognized public development file {path}")
    return data.decode("utf-8")


def conan(text):
    """Compare sentence cues and gold scopes with the distinct event mark."""
    sentences = defaultdict(list)
    for line in text.splitlines():
        if line.strip():
            fields = line.split("\t")
            if fields[7:] != ["***"] and (len(fields) < 10 or (len(fields) - 7) % 3):
                raise ValueError("expected cue/scope/event triples")
            sentences[tuple(fields[:2])].append(fields)
    counts = Counter()
    tests = {
        f"{subset}_{rule}": {"tp": 0, "fp": 0, "tn": 0, "fn": 0}
        for subset in ("verbs", "q55_verb_lemmas")
        for rule in ("sentence", "scope")
    }
    for tokens in sentences.values():
        if len({len(t) for t in tokens}) != 1:
            raise ValueError("inconsistent negation columns")
        cues = (len(tokens[0]) - 7) // 3
        counts["sentences"] += 1
        counts["tokens"] += len(tokens)
        counts["cue_sentences"] += bool(cues)
        counts["negations"] += cues
        for t in tokens:
            if not t[5].startswith("VB"):
                continue
            marked = any(x != "_" for x in t[9::3])
            scoped = any(x != "_" for x in t[8::3])
            for subset in ("verbs", "q55_verb_lemmas"):
                if subset == "q55_verb_lemmas" and t[4].lower() not in PAST:
                    continue
                for rule, pred in (("sentence", bool(cues)), ("scope", scoped)):
                    kind = ("t" if marked == pred else "f") + ("p" if pred else "n")
                    tests[subset + "_" + rule][kind] += 1
    return {"upstream": SHERLOCK, "counts": counts, "verb_token_controls": tests}


def _project(pair):
    def roles(side):
        return {
            k: len(v)
            for k, v in pair[side]["role_annotations"].items()
            if v and k != "role-spans-indices-in-all-spans"
        }

    return [
        pair["instance_id"],
        pair["frame"],
        pair["bool_platinum"],
        roles("report_dict"),
        roles("source_dict"),
    ]


def famus(rows):
    """Measure role availability, without treating two texts as two events."""
    if len({r[0] for r in rows}) != len(rows):
        raise ValueError("repeated instance")
    transfers = {}
    counts = Counter()
    for _, frame, expert, report, source in rows:
        counts["pairs"] += 1
        counts["expert_reannotations"] += int(expert)
        counts["source_adds_role"] += bool(source.keys() - report.keys())
        counts["report_adds_role"] += bool(report.keys() - source.keys())
        counts["both_add_roles"] += bool(report.keys() - source.keys()) and bool(
            source.keys() - report.keys()
        )
        if frame in ROLES:
            if frame in transfers:
                raise ValueError("unexpected repetition of development frame")
            transfers[frame] = {
                "roles": list(ROLES[frame]),
                "report": [k in report for k in ROLES[frame]],
                "source": [k in source for k in ROLES[frame]],
                "expert": expert,
            }
    return {
        "upstream": FAMUS,
        "counts": counts,
        "frames": len({r[1] for r in rows}),
        "projection_sha256": digest(rows),
        "role_presence": transfers,
        "all_three_roles": {
            side: sum(all(m[side]) for m in transfers.values())
            for side in ("report", "source")
        },
    }


def audit(conan_path, famus_path):
    a = conan(_check(conan_path, SHERLOCK))
    rows = [
        _project(json.loads(line))
        for line in _check(famus_path, FAMUS).splitlines()
        if line.strip()
    ]
    return {"conan": a, "famus": famus(rows)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--public", nargs=2, type=Path, metavar=("CONAN", "FAMUS"))
    parser.add_argument(
        "--rows", action="store_true", help="print the full synthetic fixture"
    )
    args = parser.parse_args()
    if args.public and args.rows:
        parser.error("run the public and generated panels separately")
    if args.public:
        output = audit(*args.public)
    elif args.rows:
        output = panel()
    else:
        output = synthetic_summary()
    print(json.dumps(output, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
