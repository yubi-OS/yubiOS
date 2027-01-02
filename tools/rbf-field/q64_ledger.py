"""Q64 source boundaries. A proposal cannot delete a feasible joint answer.

Three different evidence contracts:
* An ordinary report admits at most an unverified identity hint.
* Q58 checks a complete controlled sentence against all six decoded fields.
* Q59 takes a separate trusted inventory and charges for retrieving its sources.
No inference from a vector can substitute for a journal entry or a binding rule.
"""

import random
from collections import Counter
from copy import deepcopy
from functools import lru_cache

import q58_ledger
import q59d_reader as paid
import q62_context
import q63_identity
import ssm_incidence as incidence
from q55_frames import ITEMS, PAST, PEOPLE
from q57_ledger import NOUN, PART
from q59d_fixture import TITLES, digest, dumps


@lru_cache(maxsize=1)
def _context():
    return q62_context.fit()


def review(text: str, frames: list[dict]) -> dict:
    """Check one literal premise or give a soft identity hint for a doublet.

    source_match denotes exact correspondence to one uniquely scoped source
    sentence, never truth in the world. A list of partitions is conditional
    on the proposed mentions existing. No hint removes either partition.
    """
    n = len(frames)
    result = {
        "verified": False,
        "source_match": False,
        "matched": False,
        "identity": "none",
        "partitions": {1: ["0"], 2: ["00", "01"]}.get(n, []),
    }
    if not isinstance(text, str) or not text.strip() or len(text) > 4096:
        return result
    if n == 1:
        check = q58_ledger.verify(text, frames[0])
        result.update(source_match=check["unique"], matched=check["matched"])
    if n == 2:
        mentions = q62_context.infer(_context(), text)["mentions"]
        result["identity"] = q63_identity.predict(text, mentions)
    return result


def acquire(bundle, policy="value", budget=102):
    """Charge for the Q59 proof, preserving labeled joint cells on delivery.

    A conflict has zero rows. A deferral has no table at all. Rechecking a
    proof against the store is a separate offline audit in benchmark().
    """
    answer = paid.discover(bundle, policy=policy, budget=budget)
    if answer["joint"] is None:
        return dict(answer, support=None)
    packed = incidence.pack(answer["joint"])
    joint = incidence.unpack(packed)
    if [list(pair) for pair in joint] != answer["joint"]:
        raise ValueError("labeled support changed in transport")
    names, codes = incidence.relation(joint)
    return dict(answer, support=dict(zip(names, codes, strict=True)))


# New inventory names and target items disjoint from Q59 discovery.
_NAMES = [
    "Ines",
    "Bram",
    "Alta",
    "Rhys",
    "Oona",
    "Kian",
    "Xena",
    "Ewan",
    "Sybil",
    "Teo",
    "Zev",
    "Fern",
    "Jolene",
    "Cyra",
    "Niko",
    "Ula",
]
_ITEMS = [
    "ribbons",
    "wrenches",
    "folders",
    "buckles",
    "baskets",
    "stencils",
    "tumblers",
    "placards",
]
MODES = ("actual", "plan", "quote", "stale")


def _journal(n, block, mode):
    """A quartet shares its sealed ordering, headers and reports.

    Only the North rule and its corresponding manifest receipt change.
    Return logical settings separately for the partition-first oracle.
    """
    rng = random.Random(640342 + n * 100 + block)
    a, b = rng.sample(_NAMES, 2)
    v = tuple(PAST)[(n + block) % len(PAST)]
    item = rng.choice(_ITEMS)
    query = f"On Wednesday morning at North, {b} {PAST[v]} exactly 3 {item} to {a}."
    facts = tuple(rng.randrange(6) for _ in range(n))
    raw = []
    for i, code in enumerate(facts):
        x, y = (a, b) if code % 2 == 0 else (b, a)
        when = "Wednesday morning" + (" at North", " at South", "")[code // 2]
        line = (
            f"On {when}, {x} {PAST[v]} exactly 3 {item} to {y}."
            if (i + block) % 2
            else f"Exactly 3 {item} were {PART[v]} to {y} by {x} on {when}."
        )
        raw.append((0, i + 1, line))
    modes = (mode, MODES[block % 4])
    for k, (site, flag) in enumerate(zip(("North", "South"), modes, strict=True)):
        day = "Friday" if flag == "stale" else "Wednesday"
        status = "was planned" if flag == "plan" else "occurred"
        rule = f"No more than one {NOUN[v]} of {item} between {a} and {b} {status} on {day} morning at {site}."
        raw.append((k + 1, None, f'"{rule}"' if flag == "quote" else rule))
    for decoy in ("satchels", "teapots", "gloves"):
        raw.append(
            (
                3,
                None,
                f"On Wednesday morning at North, {b} {PAST[v]} exactly 3 {decoy} to {a}.",
            )
        )
    rng.shuffle(raw)
    records, receipts = {}, {}
    for topic, serial, text in raw:
        addr = f"{rng.getrandbits(64):016x}"
        title = TITLES[topic] if rng.random() < 0.6 else rng.choice(TITLES)
        body = {"serial": serial, "text": text}
        records[addr] = {"title": title, "body": body}
        receipts[addr] = digest(dumps(body))
    inventory = {"reports": n, "receipts": receipts, "query": digest(query)}
    return (
        {"manifest": inventory, "records": records, "query": query},
        facts,
        tuple(x == "actual" for x in modes),
    )


def _links():
    """Same two mentions per triplet. Vary evidence about the events only."""
    for i, a in enumerate(PEOPLE):
        b, v = PEOPLE[(i + 7) % len(PEOPLE)], tuple(PAST)[i % len(PAST)]
        item, n = ITEMS[i % len(ITEMS)], i % 10 + 2
        line = f"The clerk found two entries. {a} {PAST[v]} {n} {item} to {b}. {b} was {PART[v]} {n} {item} by {a}."
        frame = {
            "actor": a,
            "recipient": b,
            "verb": v,
            "item": item,
            "count": n,
            "negative": False,
        }
        for label, clause in zip(
            ("same", "distinct", "unknown"),
            (
                ("Both entries document a single event.", "The events were identical."),
                (
                    "The entries document two separate transfers.",
                    "The transactions were distinct.",
                ),
                ("The entries bear the same date.", "The two records were separate."),
            ),
            strict=True,
        ):
            for variant, extra in (
                ("plain", ""),
                ("incidental_uncertainty", " The typist's name is uncertain."),
            ):
                yield (
                    variant,
                    line + extra + " " + clause[(i // 2) % 2],
                    [frame, frame.copy()],
                    label,
                )


def _identity_scores():
    counts = {}
    for variant, text, frames, label in _links():
        c = counts.setdefault(variant, Counter())
        result = review(text, frames)
        if result["verified"] or result["partitions"] != ["00", "01"]:
            raise ValueError("unverified hints excluded possible groupings")
        pred = result["identity"]
        c["total"] += 1
        c["mentions_detected"] += pred != "none"
        c["correct"] += pred == label
        c["false_resolution"] += label == "unknown" and pred in ("same", "distinct")
        c["wrong_definite"] += (
            label != "unknown" and pred in ("same", "distinct") and pred != label
        )
        c["correct_definite"] += label != "unknown" and pred == label
        c["deferred_definite"] += label != "unknown" and pred in ("unknown", "none")
    return {k: dict(v) for k, v in counts.items()}


def benchmark():
    """Score paid source decisions and separately exercise proof failure modes."""
    c = Counter()
    charges = {p: Counter() for p in ("fixed", "facts", "value")}
    rows = []
    for n in (2, 3, 4):
        for block in range(16):
            variants = []
            for mode in MODES:
                bundle, facts, limits = _journal(n, block, mode)
                oracle = incidence.legacy(facts, limits)
                costs = {}
                answers = {}
                for policy, score in charges.items():
                    answer = acquire(bundle, policy)
                    answers[policy] = answer
                    joint = tuple(map(tuple, answer["joint"]))
                    if joint != oracle or not paid.verify_proof(bundle, answer):
                        raise ValueError("joint support or certificate mismatch")
                    score["exact"] += 1
                    score["cost"] += answer["cost"]
                    score["reads"] += len(answer["trace"])
                    costs[policy] = answer["cost"]
                    small = acquire(bundle, policy, 62)
                    if small["joint"] is not None and small["joint"] != answer["joint"]:
                        raise ValueError("premature certification")
                    score["certified_at_62"] += small["joint"] is not None
                # Offline interventions do not contribute to inference cost.
                answer = answers["value"]
                proof = answer["proof"]
                short = dict(answer, proof=proof[1:])
                if paid.verify_proof(bundle, short):
                    raise ValueError("accepted incomplete proof")
                tampered = deepcopy(bundle)
                tampered["records"][proof[0]]["body"]["text"] += "!"
                if acquire(tampered)["prediction"] != "defer":
                    raise ValueError("accepted corrupted citation")
                del tampered["records"][proof[0]]
                if acquire(tampered)["prediction"] != "defer":
                    raise ValueError("accepted incomplete inventory")
                c["negative_checks"] += 3
                c["journals"] += 1
                c[answer["prediction"]] += 1
                groups, bits = map(set, zip(*joint)) if joint else (set(), set())
                c["invented_by_projection"] += len(groups) * len(bits) - len(joint)
                c["coupled"] += len(groups) * len(bits) > len(joint)
                variants.append(set(joint))
                rows.append(
                    [n, block, mode, digest(dumps(bundle)), answer["support"], costs]
                )
            bound, plan, quote, stale = variants
            if plan != quote or stale != plan or not bound <= plan:
                raise ValueError("weakening created an exclusion")
            c["quartets"] += 1
            c["joint_changed"] += bound != plan
            c["verdict_changed"] += paid.verdict(bound) != paid.verdict(plan)
    return {
        "identity": _identity_scores(),
        "ledger": dict(c),
        "policies": {p: dict(counts) for p, counts in charges.items()},
        "row_sha256": digest(dumps(rows)),
    }
