"""Verify the Q65 inference API, geometry, ledger, passive return and second decode."""

from collections import Counter
from functools import cache

import numpy as np
import q65_source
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
from q65_events import decode
from q65_panel import FAMILIES
from q65_run import (
    B_TRIALS,
    C_TRIALS,
    CONFIRM,
    D_CONFIRM,
    D_RECOVERY,
    D_VALIDATE,
    DEFAULT,
    FINAL,
    Q65B,
    Q65C,
    Q65D,
    Q65E,
    frozen,
    inputs,
    readers,
)
from q65_score import groups, prediction, record


def orient(f, actor):
    if actor not in (f["actor"], f["recipient"]):
        raise ValueError("unknown participant in passive readback")
    return f if actor == f["actor"] else dict(f, actor=f["recipient"], recipient=actor)


def journal_result(ledger, trial):
    if trial in C_TRIALS:
        # The numerical run checks the exact historical ledger before publication.
        return {key: value for key, value in ledger.items() if key != "row_sha256"}
    return ledger


def deliver(folder, weights, *, guarded=False, trial=DEFAULT):
    source, _ = inputs(folder, weights, guarded=guarded, trial=trial)
    keys, meta = stream(folder, "keys")
    extra, hashes = stream(folder, "extra")
    choices = frozen(folder, "choices", guarded, trial=trial)
    if (
        meta != choices["keys"]
        or digest("\n".join(extra)) != choices["extra_digest"]
        or set(keys) & set(extra)
        or len(extra) != choices["extra"]
    ):
        raise ValueError("return inputs changed")
    rows, bank = record(folder, guarded=guarded, trial=trial)
    menus, picks = [frozen(folder, n, guarded, trial=trial) for n in ("menu", "picks")]
    feedback = Frozen(source | keys | extra)
    captions = list(keys)
    generator = Generator(weights)
    gen = AllVerbs(generator)
    models = readers(weights, folder / "q65.npz", guarded=guarded, trial=trial)
    if trial == Q65E:
        import q65e_source

        fitted = q65e_source.fit()
    elif trial in (D_RECOVERY, D_VALIDATE):
        import q65d_recovery

        fitted = q65d_recovery.fit()
    elif trial == D_CONFIRM:
        import q65d_complement

        fitted = q65d_complement.fit()
    elif trial == Q65D:
        import q65d_source

        fitted = q65d_source.fit()
    elif trial in (Q65C, CONFIRM, FINAL):
        import q65c_source

        fitted = q65c_source.fit()
    elif trial == Q65B:
        import q65b_source

        fitted = q65b_source.fit()
    else:
        fitted = q65_source.fit()

    @cache
    def again(text, arm):
        x = keys[text]
        p = (generator if arm in trial.narrow else gen).propose(x)
        if p["route"] != "event":
            return None
        vec = np.stack([feedback.bank[o["text"]] for o in p["options"]])
        return ssm._pick(x, p, vec, models[arm])["frame"]

    @cache
    def receiver(text):
        return readback(parse(text), feedback)["actor"]

    outcome = {}
    parity = Counter()
    trace = load(folder / "cuts.json")
    for r in rows:
        t = r["text"]
        k = digest(t)
        result = decode(
            t,
            fitted,
            generator,
            feedback,
            guarded=guarded,
            q65b=trial == Q65B,
            q65c=trial == Q65C,
            evidence_scope=trial in (CONFIRM, FINAL),
            q65d=trial == Q65D,
            q65e=trial == Q65E,
            complement=trial == D_CONFIRM,
            recovery=trial in (D_RECOVERY, D_VALIDATE),
        )
        if (
            result["scope"] != trace[k]["trace"]
            or result["verified"]
            or result["evidence"]["verified"]
        ):
            raise ValueError("changed context or unauthorized verification")
        before = [
            e["selection"]["frame"] if e["selection"] else None
            for e in result["events"]
        ]
        if before != prediction(r, bank, "bound"):
            raise ValueError("live span selection differs")
        if len(before) == 2 and result["evidence"]["partitions"] != ["00", "01"]:
            raise ValueError("premature exclusion")
        parity.update(
            reports=1,
            proposed=sum(bool(f) for f in before),
            two_slot=int(len(before) == 2),
        )
        after = [
            orient(f, e["readback"]["actor"]) if f else None
            for e, f in zip(result["events"], before, strict=True)
        ]
        outcome[k] = (before, after)
        if len(r["facts"]) != 1 or not menus[k]:
            continue
        for arm in ("stock", "nine", trial.target):
            g = generator if arm in trial.narrow else gen
            live = ssm.decode(source[t], g, feedback, selector=models[arm])
            expected = picks[k][trial.arms.index(arm)]
            if (
                live["verified"]
                or live["selected"]["verified"]
                or live["selected"]["index"] != expected
                or live["selected"]["caption"] != captions[menus[k][expected]]
            ):
                raise ValueError("runtime selection drift")
            parity[arm] += 1
    delivery = {}
    returns = {}
    for name, rs in groups(rows, guarded=guarded, trial=trial, folder=folder):
        agg = Counter()
        for r in rs:
            before, after = outcome[digest(r["text"])]
            gold = r["facts"]
            agg.update(
                n=1,
                exact=int(before == gold),
                g5_exact=int(after == gold),
                lost=int(before == gold and after != gold),
                repaired=int(before != gold and after == gold),
            )
        delivery[name] = agg
        if any(len(r["facts"]) != 1 for r in rs):
            continue
        returns[name] = {}
        for arm in trial.returns:
            c = Counter()
            for r in rs:
                k = digest(r["text"])
                c["n"] += 1
                if not picks[k]:
                    continue
                text = captions[menus[k][picks[k][trial.arms.index(arm)]]]
                f = bank[k]["frames"][arm]
                if parse(text) != f:
                    raise ValueError("caption drift")
                g = r["facts"][0]
                second = again(text, arm)
                received = orient(f, receiver(text))
                c.update(
                    emitted=1,
                    exact=int(f == g),
                    same=int(second == f),
                    second_exact=int(second == g),
                    wrong_retained=int(f == second and f != g),
                    g5_exact=int(received == g),
                    g5_change=int(received != f),
                    g5_repair=int(received == g and f != g),
                )
            returns[name][arm] = c
    ledger = benchmark()
    if ledger != load(PRIOR / "ledger.json"):
        raise ValueError("journal regression")
    gates = {}
    for name in FAMILIES:
        v = returns[name]
        gates[name + "_nine"] = v["nine"]["g5_exact"] > v["stock"]["g5_exact"]
        gates[name + "_wide"] = v[trial.target]["g5_exact"] > max(
            v[a]["g5_exact"] for a in ("stock", "q56")
        )
    result = {
        "runtime": parity,
        "source": delivery,
        "vector": returns,
        "stages": stages(
            rows,
            source,
            keys,
            bank,
            group_fn=lambda data: groups(
                data, guarded=guarded, trial=trial, folder=folder
            ),
        ),
        "extra": {"batches": len(hashes), "rows": len(extra)}
        if trial in B_TRIALS
        else hashes,
        "journal_regression": journal_result(ledger, trial),
        "passive": gates,
    }
    save(folder / "delivery.json", result)
    return result
