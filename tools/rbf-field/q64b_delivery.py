"""Exercise Q64b runtime, signed S0–S11 diagnostics, evidence and both return paths."""

from collections import Counter
from functools import cache

import numpy as np
import q64b_bind
import ssm
from q53_data import load, save
from q55_freeze import digest
from q55b_generate import Generator, parse
from q57_cache import stream
from q61_run import Frozen
from q63_predicate import AllVerbs
from q64_delivery import stages
from q64_events import readback
from q64_ledger import benchmark
from q64_panel import ROOT as PRIOR
from q64_reader import Router
from q64b_events import decode
from q64b_run import ARMS, frozen, inputs
from q64b_score import groups, predictions, record
from q64b_sign import SignRouter


def deliver(folder, weights):
    source, _ = inputs(folder, weights)
    keys, meta = stream(folder, "keys")
    extra, hashes = stream(folder, "extra")
    choices = frozen(folder, "choices")
    if (
        meta != choices["keys"]
        or digest("\n".join(extra)) != choices["extra_digest"]
        or set(keys) & set(extra)
        or len(extra) != choices["extra"]
    ):
        raise ValueError("return inputs changed")
    rows, bank = record(folder)
    menus, picks = [frozen(folder, n) for n in ("menu", "picks")]
    feedback = Frozen(source | keys | extra)
    captions = list(keys)
    generator = Generator(weights)
    gen = AllVerbs(generator)
    readers = {"q64": Router(weights), "q64b": SignRouter(weights)}
    source_model = q64b_bind.fit()

    @cache
    def again(text, arm):
        v = keys[text]
        proposal = gen.propose(v)
        if proposal["route"] != "event":
            return None
        vec = np.stack([feedback.bank[o["text"]] for o in proposal["options"]])
        return ssm._pick(v, proposal, vec, readers[arm])["frame"]

    @cache
    def receiver(text):
        return readback(parse(text), feedback)["actor"]

    outcome = {}
    parity = Counter()
    trace = load(folder / "cuts.json")
    for r in rows:
        text = r["text"]
        k = digest(text)
        result = decode(text, source_model, generator, feedback)
        if (
            result["scope"] != trace[k]["trace"]
            or result["verified"]
            or result["evidence"]["verified"]
        ):
            raise ValueError("changed context or unauthorized verification")
        actual = [
            e["selection"]["frame"] if e["selection"] else None
            for e in result["events"]
        ]
        if actual != predictions(r, bank, "bound"):
            raise ValueError("live source selection differs")
        if len(actual) == 2 and result["evidence"]["partitions"] != ["00", "01"]:
            raise ValueError("premature exclusion")
        parity["reports"] += 1
        parity["proposed"] += sum(bool(f) for f in actual)
        parity["two_slot"] += len(actual) == 2
        after = []
        for e, f in zip(result["events"], actual, strict=True):
            if not f:
                after.append(None)
                continue
            actor = e["readback"]["actor"]
            after.append(
                f
                if actor == f["actor"]
                else dict(f, actor=f["recipient"], recipient=actor)
            )
        outcome[k] = (actual, after)

    delivery = {}
    returns = {}
    for name, rs in groups(rows):
        c = Counter()
        for r in rs:
            before, after = outcome[digest(r["text"])]
            target = r["facts"]
            c.update(
                n=1,
                selected_exact=int(before == target),
                g5_exact=int(after == target),
                g5_losses=int(before == target and after != target),
                g5_repairs=int(before != target and after == target),
            )
        delivery[name] = c
        if any(len(r["facts"]) != 1 for r in rs):
            continue
        returns[name] = {}
        for arm in readers:
            c = Counter()
            for r in rs:
                k = digest(r["text"])
                c["n"] += 1
                if not picks[k]:
                    continue
                text = captions[menus[k][picks[k][ARMS.index(arm)]]]
                f = bank[k]["frames"][arm]
                if parse(text) != f:
                    raise ValueError("renderer lost fields")
                g = r["facts"][0]
                second = again(text, arm)
                a = receiver(text)
                restored = (
                    f if f["actor"] == a else dict(f, actor=f["recipient"], recipient=a)
                )
                c.update(
                    emitted=1,
                    exact=int(f == g),
                    same=int(f == second),
                    second_exact=int(second == g),
                    wrong_retained=int(f == second and f != g),
                    g5_exact=int(restored == g),
                    g5_change=int(restored != f),
                    g5_repair=int(restored == g and f != g),
                )
            returns[name][arm] = c
    ledger = benchmark()
    if ledger != load(PRIOR / "ledger.json"):
        raise ValueError("closed journal regression")
    result = {
        "runtime": dict(parity),
        "source": delivery,
        "vector": returns,
        "stages": stages(rows, source, keys, bank, group_fn=groups),
        "extra": hashes,
        "journal_regression": ledger,
    }
    save(folder / "delivery.json", result)
    return result
