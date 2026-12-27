"""Verify the stated premises before binding controlled reports to a scope.

The world contains North and South. An omitted site is one unknown site, never
an aggregate over sites. Each report gives or excludes an exact directed total.
Sharing a key identifies a ledger, not necessarily one occurrence. A license
restricts the two directions only at its explicit day, shift, site, pair,
action and item. Quoted sentences are mentions, not assertions.
"""

import itertools
import json
import math
import re
from collections import Counter
from collections.abc import Iterable, Mapping
from collections.abc import Set as AbstractSet

from q55_frames import FIELDS
from q56v_ledger import predict
from q57_ledger import ACTIONS, METHOD, SUPPORT, TIME, _parse

SITES = ("North", "South")
_SITE = re.compile(rf"\b(?:On|on) {TIME}(?P<suffix> at (?P<site>North|South))(?=[,.])")
_FEWER = re.compile(
    r"Fewer than two (?P<noun>[a-z]+)s (?P<who>of [a-z]+ between [A-Z][a-z]+ and [A-Z][a-z]+) "
    r"(?P<status>occurred|were planned|were possible) on (?P<time>[^.]+)\."
)


def _normalize(line):
    """Reduce one equivalent rule to Q57 English without promoting modality."""
    match = _FEWER.fullmatch(line)
    if not match or match["noun"] not in ACTIONS:
        return line
    # Both "were possible" and "were planned" are inert in this fragment.
    status = "occurred" if match["status"] == "occurred" else "was planned"
    return (
        f"No more than one {match['noun']} {match['who']} {status} on {match['time']}."
    )


def _sentence(line):
    if not isinstance(line, str) or not 0 < len(line) <= 300:
        return None
    quoted = line.startswith('"') and line.endswith('"')
    text = line[1:-1] if quoted else line
    sites = SITES
    match = _SITE.search(text)
    if match:
        sites = (match["site"],)
        text = text[: match.start("suffix")] + text[match.end("suffix") :]
    parsed = _parse(_normalize(text))
    if not parsed:
        return None
    body, windows = parsed
    keys = [
        (day, shift, site, *relation)
        for day, shift, *relation in windows
        for site in sites
    ]
    if quoted:
        return "quote", body, keys
    if "license" in body:
        if body["license"] and len(keys) != 1:
            # A limit over a larger or unresolved scope is a different problem.
            return None
        return "license" if body["license"] else "no license", body, keys
    return "fact", body, keys


def verify(line, frame):
    """Check one proposed Q55 fact against its entire cited source sentence.

    The returned keys come only from the source. Matching content is weaker
    than uniquely resolving the time and site. Neither verifies world truth.
    """
    parsed = _sentence(line)
    if not parsed or parsed[0] != "fact":
        return {"matched": False, "unique": False, "reason": "no asserted premise"}
    _, source, keys = parsed
    if not isinstance(frame, dict) or set(frame) != set(FIELDS):
        return {"matched": False, "unique": False, "reason": "invalid frame"}
    wrong = [
        k
        for k in FIELDS
        if type(frame[k]) is not type(source[k]) or frame[k] != source[k]
    ]
    return {
        "matched": not wrong,
        "unique": not wrong and len(keys) == 1,
        "mismatch": wrong,
        "keys": [list(k) for k in keys],
    }


def read(lines, query, policy="conditional", budget=256, *, proposals=None):
    """Classify from complete source lines without supplied event IDs.

    With proposals, require one six-field frame per asserted or denied fact,
    in source order. A single failed check defers the whole bundle. Dropping
    a failed premise could hide a conflict. Without proposals this is a
    separate source-only path. 'force_north' is an unsafe comparison arm.
    """
    if policy not in (*METHOD, "force_north"):
        raise ValueError("unknown direction policy")
    if type(budget) is not int or budget < 0:
        raise ValueError("budget must be a nonnegative integer")
    out = {
        "prediction": "defer",
        "spans": [],
        "bindings": {},
        "policy": policy,
        "query": query,
        "certificate": None,
        "mode": "source" if proposals is None else "verified",
    }
    target = _sentence(query)
    if not target or target[0] != "fact" or len(target[2]) != 1:
        return dict(out, reason="unsupported or ambiguous query")
    if not isinstance(lines, Iterable) or isinstance(
        lines, (str, bytes, Mapping, AbstractSet)
    ):
        return dict(out, reason="expected ordered source sentences")
    claim = dict(target[1], scope=target[2][0])
    out["query_key"] = list(claim["scope"])
    licensed = set()
    facts = []
    offset = 0
    for line in lines:
        parsed = _sentence(line)
        if not parsed:
            return dict(out, reason="unsupported sentence", offset=offset)
        kind, body, keys = parsed
        span = {
            "range": [offset, offset + len(line)],
            "text": line,
            "kind": kind,
            "parsed": body,
            "keys": [list(key) for key in keys],
        }
        out["spans"].append(span)
        offset += len(line) + 1
        if kind == "license":
            licensed.add(keys[0])
        if kind == "fact":
            if policy == "force_north" and len({k[2] for k in keys}) > 1:
                keys = [k for k in keys if k[2] == "North"]
            facts.append((span, keys))

    if proposals is not None:
        if not isinstance(proposals, (tuple, list)) or len(proposals) != len(facts):
            return dict(out, reason="expected one proposal per fact")
        for (span, _), frame in zip(facts, proposals):
            span["verification"] = verify(span["text"], frame)
        if any(not span["verification"]["matched"] for span, _ in facts):
            return dict(out, reason="premise verification failed")

    count = math.prod(len(keys) for _, keys in facts)
    if count > budget:
        return dict(out, reason="binding budget exhausted", required=count)

    method = METHOD["conditional" if policy == "force_north" else policy]
    # Record source-key indices rather than inferred occurrence identifiers.
    choices = [
        [
            (span["keys"].index(list(key)), dict(span["parsed"], scope=key))
            for key in keys
        ]
        for span, keys in facts
    ]
    feasible = set()
    labels = Counter()
    trials = []
    surviving = [set() for _ in facts]
    for assignment in itertools.product(*choices):
        indices = [i for i, _ in assignment]
        label = predict([row for _, row in assignment], claim, licensed, method)
        trials.append({"key_indices": indices, "result": label})
        labels[label] += 1
        feasible.update(SUPPORT[label])
        if label != "inconsistent":
            for survivors, index in zip(surviving, indices):
                survivors.add(index)

    out["bindings"] = dict(labels)
    out["prediction"] = next(k for k, v in SUPPORT.items() if v == feasible)
    out["certificate"] = {
        "trials": trials,
        "surviving_indices": [sorted(s) for s in surviving],
        "possible_truth": sorted(feasible),
    }
    return out


def replay(lines, query, result, **options):
    """Recompute a non-deferred certificate, including the exact cited spans."""
    if not isinstance(result, dict) or not result.get("certificate"):
        return False
    expected = read(lines, query, **options)
    return json.dumps(result, sort_keys=True) == json.dumps(expected, sort_keys=True)


def relation(result, left, right):
    """Compare two distinct fact indices, excluding licenses and quotations.

    A positive report witnesses a transfer in its direction, without picking
    one occurrence among several. Disjoint windows or reverse directions
    distinguish witnesses. Only an explicit limit can establish identity.
    Never extrapolate from the global or forced-site controls.
    """
    if result["policy"] != "conditional" or result["prediction"] == "defer":
        return "defer"
    if result["prediction"] == "inconsistent":
        return "inconsistent"
    facts = [span for span in result["spans"] if span["kind"] == "fact"]
    if left == right or not (0 <= left < len(facts) and 0 <= right < len(facts)):
        raise ValueError("expected two different fact indices")
    a, b = facts[left], facts[right]
    if any(s["parsed"]["negative"] or s["parsed"]["count"] == 0 for s in (a, b)):
        return "ambiguous"
    certified = {
        tuple(span["keys"][0]) for span in result["spans"] if span["kind"] == "license"
    }
    states = set()
    for trial in result["certificate"]["trials"]:
        if trial["result"] == "inconsistent":
            continue
        i, j = trial["key_indices"][left], trial["key_indices"][right]
        x, y = tuple(a["keys"][i]), tuple(b["keys"][j])
        if x[:3] != y[:3]:
            states.add("distinct")
        elif x != y:
            # Same physical window, but no identity model across actions,
            # items or pairs (one shipment could carry several types of item).
            return "ambiguous"
        elif a["parsed"]["actor"] != b["parsed"]["actor"]:
            states.add("distinct")
        elif x in certified:
            states.add("same")
        else:
            return "ambiguous"
    return next(iter(states)) if len(states) == 1 else "ambiguous"
