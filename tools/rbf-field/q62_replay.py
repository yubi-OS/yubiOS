"""Reproduce public decisions or rebuild the Q62 experiment with private batches."""

import argparse
import json
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

import q62_context
import q62_identity
import q62_matched
import q62_modifier
import q62_placement
import q62_run as run
import q62b_diagnostics as checks
import q62b_recount
import ssm
from q53_data import HERE, load, sha
from q55_freeze import digest
from q55b_generate import Generator, parse
from q57_cache import stream
from q61_run import Frozen
from q61_sources import carrier
from q62_events import Expanded, decode_scoped
from q62_panel import design
from q62_reference import ROOT, prepare
from q62_score import asserted, evaluate, read
from q62_selector import train
from refit_profiles import reference


def historical():
    import q61_challenge

    model = q62_context.fit()
    results = {}
    for k, rows in (
        ("challenge", q61_challenge.panel()),
        ("holdout", load(HERE / "q61_holdout.json")),
    ):
        counts = Counter()
        for r in rows:
            g = r["spans"]
            p = asserted(q62_context.infer(model, r["text"]))
            counts["reports"] += 1
            counts["empty"] += not g
            counts["alarms"] += not g and bool(p)
            counts["targets"] += len(g)
            counts["located"] += len(set(map(tuple, p)) & set(map(tuple, g)))
            counts["exact"] += list(map(list, g)) == p
        results[k] = dict(counts)
    return results


def transport(folder):
    menus, picks = read(folder)
    returned = run.fixed(folder, "return")
    received = run.fixed(folder, "received")
    if received["choices"] != sha(folder / "choices.json"):
        raise ValueError("changed return plan")
    selected = {
        menus[k][i]
        for k, a in picks.items()
        for arm, i in a.items()
        if arm.endswith("_13") and i is not None
    }
    if {digest(t) for t in selected} != returned.keys():
        raise ValueError("return coverage")
    result = {}
    for arm in ("q56", "q62"):
        choices = received["indices"][arm]
        if choices.keys() != returned.keys():
            raise ValueError("missing re-embedding")
        by_text = {}
        for t in selected:
            k = digest(t)
            menu = returned[k]
            j = choices[k]
            if (
                menu
                and (len(menu) != 13 or type(j) is not int or not 0 <= j < 13)
                or not menu
                and j is not None
            ):
                raise ValueError("invalid return")
            by_text[t] = menu[j] if menu else None
        c = Counter(
            distinct=len(selected),
            wording=sum(t == u for t, u in by_text.items()),
            frame=sum(
                u is not None and parse(t) == parse(u) for t, u in by_text.items()
            ),
        )
        for r in run.fixed(folder, "panel"):
            k = digest(r["text"])
            j = picks[k][arm + "_13"]
            if j is None:
                continue
            t = menus[k][j]
            if parse(t) != r["gold"]:
                c["wrong"] += 1
                c["wrong_stable"] += parse(t) == parse(by_text[t])
        result[arm] = dict(c)
    return result


def runtime(weights, folder):
    x, _ = stream(folder, "source")
    y, _ = stream(folder, "feedback")
    cache = Frozen(x | y)
    menus, picks = read(folder)
    generator = Generator(weights)
    selector = run.readers(weights, folder)["q62"]
    context = q62_context.fit()
    cuts = run.fixed(folder, "cuts")
    attempted = reports = whole = 0
    for r in run.fixed(folder, "reports"):
        t = r["text"]
        result = decode_scoped(t, context, generator, cache, selector)
        expected = cuts[digest(t)]["joint"]
        if result["verified"] or result["identity"] != expected["identity"]:
            raise ValueError("identity drift")
        reports += 1
        for m, a in zip(result["mentions"], expected["mentions"], strict=True):
            start, end = a["span"]
            k = digest(carrier(t, start, end))
            if (
                m["span"] != a["span"]
                or m["scope"] != a["scope"]
                or m["verified"]
                or m["text"] != t[start:end]
                or m["options"] != menus[k]
                or m["index"] != picks[k]["q62_13"]
            ):
                raise ValueError("runtime mismatch")
            attempted += 1
    for r in run.fixed(folder, "panel"):
        t = r["text"]
        k = digest(t)
        answer = ssm.decode(x[t], Expanded(generator), cache, selector=selector)
        if (
            answer["verified"]
            or answer["selected"]["verified"]
            or [o["text"] for o in answer["options"]] != menus[k]
            or answer["selected"]["index"] != picks[k]["q62_13"]
        ):
            raise ValueError("whole-vector runtime mismatch")
        whole += 1
    return {"whole": whole, "reports": reports, "mentions": attempted, "verified": 0}


def public(*, avx2=False):
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        if prepare(folder) != load(ROOT / "fit.json")["keys"]:
            raise ValueError("reference key drift")
        if design(folder) != json.loads(reference(ROOT / "audit.json", avx2=avx2)):
            raise ValueError("design drift")
    for k, value in (
        ("results", evaluate()),
        ("transport", transport(ROOT)),
        ("historical", historical()),
    ):
        if value != load(ROOT / (k + ".json")):
            raise ValueError(k + " drift")
    for name, generate in (
        ("placement", q62_matched.generate),
        ("modifier", q62_modifier.generate_modified),
    ):
        path = ROOT / name
        if list(generate()) != load(path / "panel.json"):
            raise ValueError("matched fixture drift")
        if q62_placement.evaluate(path) != load(
            path / "results.json"
        ) or q62b_recount.verify(path) != load(path / "recount.json"):
            raise ValueError("placement score drift")
    if q62_identity.evaluate() != load(
        ROOT / "identity.json"
    ) or checks.contrasts() != load(ROOT / "contrasts.json"):
        raise ValueError("identity or modifier drift")
    if checks.revisit(load(ROOT / "posthoc-picks.json")) != load(ROOT / "posthoc.json"):
        raise ValueError("retrospective score drift")
    print("Public Q62 and Q62b replay passed")


def private(raw):
    weights = raw / "weights"
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        for f in (raw / "vectors").glob("*.f32"):
            (folder / f.name).symlink_to(f.resolve(strict=True))
        prepare(folder)
        design(folder)
        train(folder, weights)
        run.fixed(folder, "fit")
        if sha(weights / "q62.npz") != sha(folder / "q62.npz"):
            raise ValueError("checkpoint drift")
        run.propose(weights, folder)
        run.select(weights, folder)
        run.receive(weights, folder)
        run.fixed(folder, "received")
        if (
            evaluate(folder) != load(ROOT / "results.json")
            or transport(folder) != load(ROOT / "transport.json")
            or runtime(weights, folder) != load(ROOT / "runtime.json")
        ):
            raise ValueError("numerical replay drift")
        for name in ("placement", "modifier"):
            work = folder / name
            work.mkdir()
            for f in (raw / name).glob("*.f32"):
                (work / f.name).symlink_to(f.resolve(strict=True))
            if name == "placement":
                q62_matched.prepare(folder, work)
            else:
                q62_modifier.prepare(folder / "placement", work)
            if sha(work / "q62-presence.npy") != sha(weights / "q62-presence.npy"):
                raise ValueError("presence drift")
            q62_placement.propose(weights, work)
            q62_placement.select(weights, folder, work)
            if q62_placement.evaluate(work) != load(ROOT / name / "results.json"):
                raise ValueError("matched replay drift")
        if checks.retrospective(weights, folder) != load(ROOT / "posthoc-picks.json"):
            raise ValueError("scoped-local runtime drift")
    print("Private Q62 and Q62b replay passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--avx2", action="store_true", help="Use public Haswell receipts")
    mode.add_argument("--private", type=Path)
    args = parser.parse_args()
    public(avx2=args.avx2)
    if args.private:
        private(args.private)
