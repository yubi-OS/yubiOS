"""Q65b supplemental return paths on exact cached inputs only.

All six vector readers use the same reports at a given stage. A missing key
never becomes an abstention, a zero vector or an inferred match. Source binding
uses its own cohort. Subgroups overlap and are not independent replications.
"""

from collections import Counter
from functools import cache as memo

import numpy as np
import q65b_source
import ssm
from q53_data import load, save, sha
from q55_freeze import digest
from q55b_generate import Generator, parse
from q56_select import Selector
from q61_run import Frozen
from q61_sources import carrier
from q63_predicate import AllVerbs
from q64_events import readback
from q64_ledger import benchmark
from q64_run import menu, passive
from q64b_panel import accepted
from q65_delivery import orient
from q65_events import decode
from q65_reader import Reader
from q65_run import DEFAULT, Q65B, panel_stream
from q65_score import groups
from q65b_feedback import ARMS, CACHE, ROOT, archive, read
from q65b_reader import Reader as Specialist


def _plans(folder, generator, bank):
    """Resolve exact requirements from frozen decisions before scoring."""
    caps, menus, _ = archive(folder)
    cuts = load(folder / "cuts.json")
    picks = read("picks")

    @memo
    def secondary(t, narrow):
        return menu(generator if narrow else wide, bank[t])

    wide = AllVerbs(generator)
    for r in load(folder / "panel.json"):
        text = r["text"]
        k = digest(text)
        spans = [carrier(text, *m["span"]) for m in accepted(cuts[k]["trace"])]
        matched = []
        required = set()
        for s, m in zip(spans, accepted(cuts[k]["trace"]), strict=True):
            sk = digest(s)
            if sk not in menus:
                break
            options = [caps[j] for j in menus[sk]]
            required.update(options)
            f = m["frame"]
            matched.append(f if any(parse(t) == f for t in options) else None)
        source = None
        if len(matched) == len(spans) and required <= bank.keys():
            source = (matched, {t for f in matched if f for t in passive(f)})
        vector = None
        if len(r["facts"]) == 1 and menus[k] and all(caps[j] in bank for j in menus[k]):
            selected = [caps[menus[k][j]] for j in picks[k][1]]
            second = {
                u
                for arm, t in zip(ARMS, selected, strict=True)
                for u in secondary(t, arm in Q65B.narrow)
            }
            vector = (
                selected,
                {u for t in selected for u in passive(parse(t))},
                second,
            )
        yield r, source, vector


def dependencies(folder, weights, bank):
    """List only supplementary keys needed beyond the fixed first menu."""
    extra = set()
    for _, source, vector in _plans(folder, Generator(weights), bank):
        if source:
            extra.update(source[1])
        if vector:
            extra.update(vector[1], vector[2])
    return extra - bank.keys()


def _inputs(folder, cache, caps, available):
    aux = folder / "auxiliary.json"
    raw = folder / "auxiliary.f32"
    if (
        sha(cache) != CACHE
        or sha(aux)
        != "7bb8af3ad361289f9a1c3fa4368fedc2a91d9bf0335c115dab7950cad49502fb"
        or sha(raw)
        != "3584213e28b89815e354595686dc30688d5f67982fed619e595c986b6d3ccfec"
        or sha(folder / "cuts.json") != load(ROOT / "design.json")["cuts"]
        or sha(folder / "panel.json") != load(ROOT / "inventory.json")["panel"]
    ):
        raise ValueError("Q65b supplemental input drift")
    source, receipt = panel_stream(folder)
    for stem, hashes in read("lists")["source"].items():
        if not stem.startswith("span"):
            continue
        labels, rows = folder / (stem + ".json"), folder / (stem + ".f32")
        if [sha(labels), sha(rows)] != hashes:
            raise ValueError("supplemental span drift")
        receipt[stem] = hashes
        source.update(
            zip(load(labels), np.fromfile(rows, "<f4").reshape(-1, 1024), strict=True)
        )
    if receipt != read("lists")["source"]:
        raise ValueError("supplemental query drift")
    bank = dict(
        zip(
            (caps[i] for i in available),
            np.fromfile(cache, "<f4").reshape(-1, 1024),
            strict=True,
        )
    )
    extra = dict(zip(load(aux), np.fromfile(raw, "<f4").reshape(-1, 1024), strict=True))
    if (
        len(bank) != len(available)
        or set(bank) & set(extra)
        or set(source) & (bank.keys() | extra.keys())
    ):
        raise ValueError("overlapping key inventory")
    return source, bank, extra


def run(folder, weights, cache):
    """Replay using private first-menu and auxiliary keys, never imputation."""
    caps, menus, available = archive(folder)
    src, bank, extra = _inputs(folder, cache, caps, available)
    picks, cuts = read("picks"), load(folder / "cuts.json")
    generator = Generator(weights)
    wide = AllVerbs(generator)
    fitted = q65b_source.fit()
    feedback = Frozen(src | bank | extra)
    first = Frozen(bank)
    returns = Frozen(bank | extra)
    selectors = [
        Selector(weights),
        Reader(weights, DEFAULT.root / "q65.npz"),
        Specialist(weights, DEFAULT.root / "q65.npz"),
    ]
    methods = dict(zip(ARMS, selectors * 2, strict=True))

    @memo
    def again(t, arm):
        gen = generator if arm in Q65B.narrow else wide
        p = gen.propose(bank[t])
        if p["route"] != "event":
            return None
        vectors = np.stack([returns.bank[o["text"]] for o in p["options"]])
        return ssm._pick(bank[t], p, vectors, methods[arm])["frame"]

    @memo
    def passive_frame(t):
        f = parse(t)
        return orient(f, readback(f, returns)["actor"])

    outcomes = {}
    needed = set()
    for r, source, vector in _plans(folder, generator, bank):
        t = r["text"]
        k = digest(t)
        if k in outcomes:
            raise ValueError("duplicate report")
        record = {}
        outcomes[k] = record
        if source:
            expected, keys = source
            needed.update(keys)
            if keys <= returns.bank.keys():
                observed = decode(t, fitted, generator, feedback, q65b=True)
                events = observed["events"]
                before = [
                    e["selection"]["frame"] if e["selection"] else None for e in events
                ]
                if (
                    before != expected
                    or observed["scope"] != cuts[k]["trace"]
                    or observed["verified"]
                    or observed["evidence"]["verified"]
                    or any(e["verified"] for e in events)
                    or (
                        len(before) == 2
                        and observed["evidence"]["partitions"] != ["00", "01"]
                    )
                ):
                    raise ValueError("live source drift")
                after = [
                    orient(f, e["readback"]["actor"]) if f else None
                    for f, e in zip(before, events, strict=True)
                ]
                record["source"] = (before, after)
        if vector:
            names, passive_keys, second_keys = vector
            needed.update(passive_keys, second_keys)
            decoded = []
            for arm, caption, index in zip(ARMS, names, picks[k][1], strict=True):
                gen = generator if arm in Q65B.narrow else wide
                live = ssm.decode(src[t], gen, first, selector=methods[arm])
                choice = live["selected"]
                expected = [caps[j] for j in menus[k][: 9 if gen is generator else 29]]
                if (
                    live["verified"]
                    or choice["verified"]
                    or choice["index"] != index
                    or choice["caption"] != caption
                    or [o["text"] for o in live["options"]] != expected
                ):
                    raise ValueError("live vector drift")
                decoded.append(choice["frame"])
            record["first"] = decoded
            if passive_keys <= returns.bank.keys():
                record["passive"] = [passive_frame(t) for t in names]
            if second_keys <= returns.bank.keys():
                record["second"] = [
                    again(t, arm) for arm, t in zip(ARMS, names, strict=True)
                ]
    ledger = benchmark()
    if ledger != load(ROOT.parent / "q64/ledger.json"):
        raise ValueError("journal regression")
    rows = load(folder / "panel.json")
    result = {
        "picks": sha(ROOT / "feedback-picks.json"),
        "cache": CACHE,
        "auxiliary": {
            "texts": sha(folder / "auxiliary.json"),
            "rows": sha(folder / "auxiliary.f32"),
            "needed": len(needed - bank.keys()),
            "available": len(extra),
        },
        "journal_regression": ledger,
        "all": _summarize(rows, outcomes, menus),
        "groups": {
            name: _summarize(rs, outcomes, menus)
            for name, rs in groups(rows, trial=Q65B)
        },
    }
    save(folder / "feedback-delivery.json", result)
    return result


def _summarize(rows, outcomes, menus):
    source = Counter(n=len(rows), live=0, proposed=0, exact=0, g5_exact=0)
    vectors = Counter(singles=0, route_failures=0, first=0, passive=0, second=0, both=0)
    scores = {
        name: {arm: Counter() for arm in ARMS}
        for name in ("first", "passive", "second")
    }
    for r in rows:
        k = digest(r["text"])
        gold = r["facts"]
        record = outcomes[k]
        if "source" in record:
            before, after = record["source"]
            source.update(
                live=1,
                proposed=int(any(before)),
                exact=int(before == gold),
                g5_exact=int(after == gold),
                false_emissions=int(not gold and any(before)),
                two_slot=int(len(before) == 2),
            )
        if len(gold) != 1:
            continue
        vectors.update(
            singles=1,
            route_failures=int(not menus[k]),
            both=int("passive" in record and "second" in record),
        )
        for stage, arms in scores.items():
            if stage not in record:
                continue
            vectors[stage] += 1
            for arm, f, g in zip(ARMS, record["first"], record[stage], strict=True):
                arms[arm].update(exact=int(f == gold[0]))
                if stage != "first":
                    arms[arm].update(
                        returned_exact=int(g == gold[0]),
                        same=int(g == f),
                        wrong_retained=int(f != gold[0] and f == g),
                        lost=int(f == gold[0] and f != g),
                        repaired=int(f != gold[0] and g == gold[0]),
                    )
    return {
        "source": source,
        "vector": vectors,
        "matched": {stage: arms for stage, arms in scores.items() if vectors[stage]},
    }
