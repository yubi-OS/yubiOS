"""Opt-in source bridge to Q58 and Q59. Only a checked citation can constrain a world."""

import re
from itertools import combinations, product

import q58_ledger as ledger
import q59_joint
import q66c_scope
from q55_frames import FIELDS, PAST
from q57_ledger import PART, SUPPORT
from q58_runtime import SourceIndex
from q58v_partitions import pairs, rebuild


def propose(line):
    """Project six content fields. Day and identity must come from full source.

    A closed-grammar fallback covers e.g. exact denials the prose reader missed.
    Never replace a conflicting proposal with this fallback.
    """
    events = q66c_scope.extract(line)["events"]
    if events:
        return [
            (e["span"], {k: e["frame"][k] for k in FIELDS}, "q66c")
            for e in events
            if e["status"] == "asserted"
        ]
    parsed = ledger._sentence(line)
    if parsed and parsed[0] == "fact":
        return [([0, len(line)], parsed[1], "q58")]
    return []


def _defer(reason):
    return {"prediction": "defer", "reason": reason, "joint": [], "evidence": []}


def joint(lines, query, *, reader=propose, budget=256):
    """Recheck every retrieved premise and retain all permitted scope assignments.

    Offsets refer to the original newline-joined source, even when the index
    excludes an intervening distractor. A denial or zero constrains the total
    without introducing a positive occurrence in the identity partition.
    """
    index = SourceIndex(lines)
    lines = index.lines
    result = index.answer(query, budget=budget)
    if not result.get("certificate"):
        return _defer(result["reason"])
    offsets = []
    cursor = 0
    for line in lines:
        offsets.append(cursor)
        cursor += len(line) + 1
    evidence = []
    proposals = []
    for i, s in zip(result["indices"], result["spans"], strict=True):
        start = offsets[i]
        record = {
            "line": i,
            "span": [start, start + len(lines[i])],
            "kind": s["kind"],
            "keys": s["keys"],
            "parsed": s["parsed"],
        }
        if s["kind"] == "fact":
            # The complete sentence sets the keys. Check the reported predicate
            # actually lies in each candidate's local span before citing it.
            alternatives = []
            verified = []
            for (a, b), frame, origin in reader(lines[i]):
                if (
                    not 0 <= a < b <= len(lines[i])
                    or not ledger.verify(lines[i], frame)["matched"]
                ):
                    continue
                verb = frame["verb"]
                if not set(re.findall(r"[a-z]+", lines[i][a:b])).intersection(
                    (verb, PAST[verb], PART[verb])
                ):
                    continue
                verified.append(frame)
                alternatives.append(
                    {"origin": origin, "mention": [start + a, start + b]}
                )
            if not alternatives:
                return _defer("unverified premise")
            # All survivors match exactly, so repeated candidates supply no
            # independent evidence. Use the verified content only once.
            record["alternatives"] = alternatives
            proposals.append(verified[0])
        evidence.append(record)
    selected = [lines[i] for i in result["indices"]]
    checked = ledger.read(selected, query, budget=budget, proposals=proposals)
    if (
        not checked.get("certificate")
        or checked["certificate"] != result["certificate"]
        or not index.replay(query, result, budget=budget)
    ):
        return _defer("verification disagreement")
    facts = [e for e in evidence if e["kind"] == "fact"]
    licensed = {tuple(e["keys"][0]) for e in evidence if e["kind"] == "license"}
    occupied = [
        i
        for i, e in enumerate(facts)
        if not e["parsed"]["negative"] and e["parsed"]["count"] > 0
    ]
    if len(occupied) > 6:
        return _defer("partition budget exhausted")
    envelope = set()
    witnesses = []
    for trial in checked["certificate"]["trials"]:
        truth = SUPPORT[trial["result"]]
        if not truth:
            continue
        slots = [
            tuple(f["keys"][k])
            for f, k in zip(facts, trial["key_indices"], strict=True)
        ]
        binary = {}
        for a, b in combinations(range(len(occupied)), 2):
            i, j = occupied[a], occupied[b]
            separate = (
                slots[i] != slots[j]
                or facts[i]["parsed"]["actor"] != facts[j]["parsed"]["actor"]
            )
            binary[a, b] = (
                "distinct"
                if separate
                else "same"
                if slots[i] in licensed
                else "ambiguous"
            )
        parts = ["".join(map(str, p)) for p in rebuild(len(occupied), binary)]
        envelope.update(product(parts, truth))
        witnesses.append(dict(trial, partitions=parts))
    return {
        "prediction": checked["prediction"],
        "evidence": evidence,
        "partition_lines": [facts[i]["line"] for i in occupied],
        "witnesses": witnesses,
        "joint": [list(x) for x in sorted(envelope)],
    }


def _rewrite(lines, receipt):
    """Send independently worded active facts, keeping scope, rules and quotes."""
    out = list(lines)
    for e in receipt["evidence"]:
        if e["kind"] != "fact":
            continue
        f = e["parsed"]
        days, shifts, sites = zip(*(k[:3] for k in e["keys"]), strict=True)
        when = days[0] + " " + " or ".join(dict.fromkeys(shifts))
        if len(set(sites)) == 1:
            when += " at " + sites[0]
        verb = "did not " + f["verb"] if f["negative"] else PAST[f["verb"]]
        out[e["line"]] = (
            f"On {when}, {f['actor']} {verb} exactly {f['count']} {f['item']} to {f['recipient']}."
        )
    return out


def replay(lines, query):
    result = joint(lines, query)
    if result["prediction"] == "defer":
        raise ValueError(result["reason"])
    returned = _rewrite(lines, result)
    back = joint(returned, query)

    def projection(r):
        return [(e["line"], e["parsed"], e["kind"], e["keys"]) for e in r["evidence"]]

    if (
        back["prediction"] == "defer"
        or projection(result) != projection(back)
        or any(
            result[k] != back[k]
            for k in ("joint", "partition_lines", "prediction", "witnesses")
        )
    ):
        raise ValueError("changed event binding at delivery")
    return result


def four(pattern):
    when = {"M": "morning", "N": "morning or afternoon at North"}
    lines = [
        f"Exactly 29 rivets were mailed to Torin by Elara on Wednesday {when[k]}."
        if i % 2
        else f"On Wednesday {when[k]}, Elara mailed exactly 29 rivets to Torin."
        for i, k in enumerate(pattern)
    ]
    lines.extend(
        f"On Wednesday {s}, there was at most one mailing of rivets between Torin and Elara."
        for s in ("morning at North", "morning at South", "afternoon at North")
    )
    query = "On Wednesday morning at North, Elara mailed exactly 29 rivets to Torin."
    result = replay(lines, query)
    actual = {p for p, _ in result["joint"]}
    # Independent, direct enumeration of the three physical slots.
    domains = {"M": (0, 1), "N": (0, 2)}
    expected = set()
    for slots in product(*(domains[s] for s in pattern)):
        ids = {}
        expected.add("".join(str(ids.setdefault(x, len(ids))) for x in slots))
    if expected != actual:
        raise ValueError("assignment mismatch")
    projected = list(rebuild(4, pairs(actual)))
    return dict(
        result,
        lines=lines,
        query=query,
        partitions=len(actual),
        pair_only=len(projected),
        pair_and_cap=sum(len(set(p)) <= 3 for p in projected),
    )


def experiment():
    decks = []
    rows = [(0, 4, 2, a, b, 6) for a, b in product(range(3), range(3, 6))]
    # A witness where the product of the two projections is strictly too large.
    rows.append((0, 3, 5, 1, 3, 6))
    for row in rows:
        lines = q59_joint.render(row)
        prediction, _, envelope = q59_joint.solve(lines)
        result = replay(lines, q59_joint.QUERY)
        if result["prediction"] != prediction or result["joint"] != [
            list(x) for x in envelope
        ]:
            raise ValueError("Q59 mismatch")
        decks.append(
            {"deck": list(row), "prediction": prediction, "joint": result["joint"]}
        )
    q = q59_joint.QUERY
    deny = q.replace("sent", "did not send")
    controls = {
        "exact_denial": [deny],
        "zero": [q.replace("3", "0")],
        "contradiction": [q, deny],
        "missing": [],
        "affirmed": [q],
        "no_source_support": ['"' + q + '"'],
    }
    return {
        "four": {p: four(p) for p in ("MMMN", "MMNN")},
        "Q59": decks,
        "outcomes": {k: replay(v, q) for k, v in controls.items()},
        "unsupported": joint(["Vian may have sent bowls."], q),
    }
