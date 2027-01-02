"""Q67a/d. Exhaustive logical checks and paid-read controls, no embeddings.

The partition-first oracle never calls Q59's reader. Only the comparison and
scheduling code uses lookup. A certificate covers the full joint relation,
not the sequence of requests or a particular proof's wording.
"""

import json
from collections import Counter
from functools import cache
from itertools import combinations, permutations, product
from math import prod
from pathlib import Path

import q59d_fixture as fixture
import q59d_reader as reader

RESULT = Path(__file__).resolve().parents[2] / "papers/data/rbf-field/q67/oracle.json"


@cache
def labels(n):
    """Quotient every labeling by first occurrence, for at most four reports."""

    def canonical(row):
        order = list(dict.fromkeys(row))
        return "".join(str(order.index(x)) for x in row)

    return sorted({canonical(row) for row in product(range(n), repeat=n)})


def block_slots(partition, options):
    return [
        set.intersection(
            *(s for k, s in zip(partition, options, strict=True) if k == j)
        )
        for j in sorted(set(partition))
    ]


def hall_control(pattern):
    """M = either office in the morning. N = North on either shift."""
    locations = {"M": {"amN", "amS"}, "N": {"amN", "pmN"}}
    offers = [locations[c] for c in pattern]
    partitions = labels(4)
    capped = [p for p in partitions if len(set(p)) <= 3]
    feasible = []
    for p in capped:
        blocks = block_slots(p, offers)
        hall = all(
            len(set.union(*subset)) >= k
            for k in range(1, len(blocks) + 1)
            for subset in combinations(blocks, k)
        )
        direct = any(
            all(slot in group for slot, group in zip(slots, blocks, strict=True))
            for slots in permutations(("amN", "amS", "pmN"), len(blocks))
        )
        if direct != hall:
            raise AssertionError((pattern, p))
        if direct:
            feasible.append(p)
    return {"partitions": len(partitions), "capped": len(capped), "feasible": feasible}


def oracle(row):
    """Intersect mention possibilities per event, then assign site-direction cells."""
    facts, caps = row[:-2], row[-2:]
    options = [{v} if v < 4 else {v - 4, v - 2} for v in facts]
    joint = set()
    for p in labels(len(facts)):
        for cells in product(*block_slots(p, options)):
            if any(
                on and sum(c // 2 == site for c in cells) > 1
                for site, on in enumerate(caps)
            ):
                continue
            if any(cells.count(c) > 3 for c in cells):
                continue
            # Cell 1 witnesses the claim. A binding North cap and cell 0 refute it.
            if 1 not in cells:
                joint.add((p, False))
            if not (caps[0] and 0 in cells):
                joint.add((p, True))
    return tuple(sorted(joint))


def marginals(answer):
    return frozenset(p for p, _ in answer), frozenset(t for _, t in answer)


def alphabet(n):
    if type(n) is not int or n not in (2, 3, 4):
        raise ValueError("outside bounded Q59")
    return ((0, 1, 2, 3, 4, 5),) * n + ((0, 1),) * 2


@cache
def schedule(h):
    """Minimize total reads over equiprobable completions with known addresses.

    Each unresolved history pays one read per completion, then the sum of
    child costs. Ties go to the first address. This logical control does not
    assume that an unordered journal reveals its addresses or title classes.
    """
    if reader.lookup(h)[0] is not None:
        return 0, None
    hidden = [
        (i, domain) for i, domain in enumerate(alphabet(len(h) - 2)) if h[i] is None
    ]
    size = prod(len(domain) for _, domain in hidden)
    return min(
        (size + sum(schedule(h[:i] + (v,) + h[i + 1 :])[0] for v in domain), i)
        for i, domain in hidden
    )


def acquire_slots(n, read, *, budget, adaptive=False):
    """Read a bounded number of verified slots, retaining None for deferral."""
    domains = alphabet(n)
    if type(budget) is not int or budget < 0:
        raise ValueError("budget")
    h = (None,) * len(domains)
    trace = []
    while True:
        joint = reader.lookup(h)[0]
        if joint is not None or len(trace) == budget:
            return joint, tuple(trace)
        i = schedule(h)[1] if adaptive else h.index(None)
        v = read(i)
        if type(v) is not int or v not in domains[i]:
            raise ValueError("invalid disclosure")
        trace.append((i, v))
        h = h[:i] + (v,) + h[i + 1 :]


def logical_trial(n):
    domains = alphabet(n)
    answers = {row: oracle(row) for row in product(*domains)}
    traps = []
    histories = determined = 0
    for h in product(*(d + (None,) for d in domains)):
        histories += 1
        options = [d if x is None else (x,) for x, d in zip(h, domains, strict=True)]
        joints = {answers[row] for row in product(*options)}
        expected = next(iter(joints)) if len(joints) == 1 else None
        determined += expected is not None
        if reader.lookup(h)[0] != expected:
            raise AssertionError(("lookup disagreement", h))
        if expected is None and len({marginals(j) for j in joints}) == 1:
            traps.append(h)

    widths = {"ordered": Counter(), "adaptive": Counter()}
    verdicts = Counter()
    strict = 0
    for row, truth in answers.items():
        partitions, values = marginals(truth)
        strict += len(partitions) * len(values) > len(truth)
        verdicts[reader.verdict(truth)] += 1
        for mode, counts in widths.items():
            joint, trace = acquire_slots(
                n, row.__getitem__, budget=n + 2, adaptive=mode == "adaptive"
            )
            if joint != truth or len({i for i, _ in trace}) != len(trace):
                raise AssertionError((mode, row, trace))
            counts[len(trace)] += 1
    if (
        sum(k * v for k, v in widths["adaptive"].items())
        != schedule((None,) * (n + 2))[0]
    ):
        raise AssertionError("adaptive policy and dynamic program differ")
    return {
        "complete": len(answers),
        "verdicts": dict(verdicts),
        "strict_projection_losses": strict,
        "histories_including_complete": histories,
        "determined": determined,
        "marginal_stop_traps": len(traps),
        "traps_sha256": fixture.digest(fixture.dumps(traps)),
        "all_slot_reads": len(answers) * len(domains),
        "certified": {
            mode: {
                "total_reads": sum(k * v for k, v in counts.items()),
                "reports_by_reads": {str(k): v for k, v in sorted(counts.items())},
            }
            for mode, counts in widths.items()
        },
    }


class CountingStore(reader.Store):
    """Count calls independently of the selector's own charge report."""

    def __init__(self, bundle):
        super().__init__(bundle)
        self.charges = Counter()

    def inventory(self):
        self.charges["manifest"] += 2
        return super().inventory()

    def title(self, addr):
        self.charges["titles"] += 1
        return super().title(addr)

    def fetch(self, addr):
        self.charges["retrieval"] += 7
        return super().fetch(addr)

    def verify(self, addr, body):
        self.charges["verification"] += 3
        return super().verify(addr, body)


def scan_all(store):
    """Full-cost baseline. Read and check every record, including distractors."""
    query, n, addresses = store.inventory()
    target = reader.parse_query(query)
    row = [None] * (n + 2)
    for addr in addresses:
        body = store.fetch(addr)
        if not store.verify(addr, body):
            raise ValueError("unverified body")
        i, value, _ = reader.parse_card(body, target, n)
        if i is not None:
            if row[i] is not None:
                raise ValueError("duplicate slot")
            row[i] = value
    if None in row:
        raise ValueError("missing slot")
    return tuple(row)


def journals():
    """Exercise Q59d's real fixed-order verifier with unknown slot locations."""
    seen, inputs = [], []
    saved = Counter()
    paid = full = 0
    for bundle, hidden in fixture.cases():
        # Fixed requests need no title charges. The sealed key enters only after execution.
        pruned = CountingStore(bundle)
        result = reader.acquire(pruned, policy="fixed", budget=102)
        baseline = CountingStore(bundle)
        observed = scan_all(baseline)
        row = tuple(hidden["facts"]) + tuple(
            int(s == "actual") for s in hidden["modes"]
        )
        truth = oracle(row)
        m = len(bundle["records"])
        k = len(result["trace"])
        if not (
            observed == row
            and result["joint"] == [list(pair) for pair in truth]
            and pruned.charges == Counter(result["charges"])
            and baseline.charges.total() == 2 + 10 * m
            and result["cost"] == 2 + 10 * k
            and reader.verify_proof(bundle, result)
            and reader.replay(bundle, result)
        ):
            raise AssertionError(("journal or receipt disagreement", len(seen)))
        # At one credit below the measured cost the last body cannot be purchased.
        short = reader.discover(bundle, policy="fixed", budget=result["cost"] - 1)
        if (
            short["reason"] != "budget"
            or short["joint"] is not None
            or short["cost"] != result["cost"] - 10
        ):
            raise AssertionError(("premature certificate", len(seen)))
        inputs.append(bundle)
        seen.append(result)
        saved[m - k] += 1
        paid += pruned.charges.total()
        full += baseline.charges.total()
    return {
        "cases": len(seen),
        "verified_and_replayed": len(seen),
        "deferred_one_credit_short": len(seen),
        "full_credits": full,
        "fixed_pruned_credits": paid,
        "journals_by_skipped_fetches": {str(k): v for k, v in sorted(saved.items())},
        "inputs_sha256": fixture.digest(fixture.dumps(inputs)),
        "answers_sha256": fixture.digest(fixture.dumps(seen)),
    }


def run():
    return {
        "scope": "Q58v and Q59d finite grammar. Uniform logical rows and fixed journal order.",
        "q58v": {pattern: hall_control(pattern) for pattern in ("MMMN", "MMNN")},
        "logical": {str(n): logical_trial(n) for n in (2, 3, 4)},
        "journals": journals(),
    }


if __name__ == "__main__":
    RESULT.write_text(json.dumps(run(), sort_keys=True, indent=2) + "\n")
