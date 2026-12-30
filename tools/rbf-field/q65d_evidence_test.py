"""Offline Q65d attribution triplets. Readers see one report at a time.

prepare and feedback do not consult the target frames or use a partner's
decision. The union of needed embeddings is a cache, never a shared menu.
Only run joins outcomes to the matched sets and labels.
"""

import json
from collections import Counter
from pathlib import Path

import q65c_evidence
import q65d_source
from q53_data import load, save, sha
from q55_data import batches
from q55_frames import PAST
from q55_freeze import digest
from q55b_generate import Generator, parse
from q57_cache import stream
from q61_run import Frozen
from q61_sources import carrier
from q63_predicate import AllVerbs
from q64_events import readback
from q64_run import menu, passive
from q64b_panel import accepted
from q65_delivery import orient

READERS = {"q65c": q65c_evidence, "q65d": q65d_source}
PAIR = ("uncertain", "asserted")
TRIPLE = (*PAIR, "unrelated")


def readers(confirmation=False):
    """Freeze the original Q65d reader as an extra control on confirmation."""
    if not confirmation:
        return READERS
    import q65d_complement

    if confirmation == "q65e":
        import q65e_source

        return {**readers("recovery"), "q65e": q65e_source}
    if confirmation == "recovery":
        import q65d_recovery

        return {
            "q65c": q65c_evidence,
            "original": q65d_source,
            "complement": q65d_complement,
            "q65d": q65d_recovery,
        }
    return {"q65c": q65c_evidence, "original": q65d_source, "q65d": q65d_complement}


def _read(rows, conditions, *, confirmation=False):
    reports = [r[key] for r in rows for key in conditions]
    if len(reports) != len(set(reports)):
        raise ValueError("duplicate attribution report")
    bank = {}
    for name, reader in readers(confirmation).items():
        model = reader.fit()
        out = bank[name] = {}
        for text in sorted(reports, key=digest):
            entries = out[text] = []
            for m in accepted(reader.infer(model, text)):
                a, b = m["span"]
                if not 0 <= a < b <= len(text):
                    raise ValueError("invalid warrant source offsets")
                entries.append((carrier(text, a, b), m["frame"]))
    return bank


def _sources(bank):
    return sorted(
        {t for reports in bank.values() for row in reports.values() for t, _ in row},
        key=digest,
    )


def prepare(folder, *, confirmation=False):
    folder = Path(folder)
    texts = _sources(
        _read(load(folder / "warrants.json"), TRIPLE, confirmation=confirmation)
    )
    batches(folder, "wspan", texts)
    return len(texts)


def _checked(folder, tag, texts):
    if not texts and not any(folder.glob(tag + "[0-9]*.json")):
        return {}, {}
    vectors, manifest = stream(folder, tag)
    if list(vectors) != texts:
        raise ValueError("warrant batch mismatch " + tag)
    return vectors, manifest


def _bind(folder, weights, bank):
    vectors, manifest = _checked(folder, "wspan", _sources(bank))
    generator = AllVerbs(Generator(weights))
    offered = {s: [parse(t) for t in menu(generator, x)] for s, x in vectors.items()}
    bound = {}
    needed = set()
    for name, records in bank.items():
        out = bound[name] = {}
        for text, entries in records.items():
            frames = out[text] = [f if f in offered[s] else None for s, f in entries]
            for frame in frames:
                if frame is not None:
                    needed.update(passive(frame))
    return bound, sorted(needed, key=digest), manifest


def feedback(folder, weights, *, confirmation=False):
    folder = Path(folder)
    bank = _read(load(folder / "warrants.json"), TRIPLE, confirmation=confirmation)
    _, texts, _ = _bind(folder, weights, bank)
    batches(folder, "wreturn", texts)
    return len(texts)


def _direct(records):
    return {text: [f for _, f in mentions] for text, mentions in records.items()}


def _receive(records, cache):
    return {
        text: [orient(f, readback(f, cache)["actor"]) if f else None for f in frames]
        for text, frames in records.items()
    }


def _stats(rows, predictions, conditions):
    # A missing menu choice is an unsupported slot, not an exact empty list.
    correct = []
    result = {"n": len(rows)}
    for key in conditions:
        observed = [predictions[r[key]] for r in rows]
        truth = [[r["fact"]] if key == "asserted" else [] for r in rows]
        hits = [p == g for p, g in zip(observed, truth, strict=True)]
        correct.append(hits)
        result[key] = {
            "exact": sum(hits),
            "emitted": sum(sum(f is not None for f in fs) for fs in observed),
            "unsupported": sum(fs.count(None) for fs in observed),
            "false_alarm": sum(
                not g and any(p) for p, g in zip(observed, truth, strict=True)
            ),
        }
    result["complete"] = sum(all(hits) for hits in zip(*correct, strict=True))
    return result


def _split(rows, predictions, conditions):
    return {
        "all": _stats(rows, predictions, conditions),
        **{
            key: _stats(
                [r for r in rows if r["fact"]["negative"] is sign],
                predictions,
                conditions,
            )
            for key, sign in (("positive", False), ("negative", True))
        },
    }


def gates(tables, *, confirmation=False):
    checks = {}
    baselines = ("q65c", "original") if confirmation else ("q65c",)
    if set(tables) != set(readers(confirmation)):
        raise ValueError("wrong evidence comparison readers")
    for stage in ("direct", "bound"):
        proposed = tables["q65e" if confirmation == "q65e" else "q65d"][stage]["all"]
        prior = [tables[key][stage]["all"] for key in baselines]
        if any(t["n"] != 48 for t in [proposed, *prior]):
            raise ValueError("wrong number of matched triplets")
        checks[stage + "_gain"] = proposed["complete"] > max(
            t["complete"] for t in prior
        )
        for key in ("uncertain", "unrelated"):
            checks[stage + "_" + key] = proposed[key]["false_alarm"] == 0
    return checks


def _fingerprint(manifest):
    return digest(json.dumps(manifest, sort_keys=True))


def run(folder, weights, *, confirmation=False):
    folder = Path(folder)
    rows = load(folder / "warrants.json")
    development = load(folder / "attribution.json")
    if len(development) != 24 or Counter(
        (r["fact"]["verb"], r["fact"]["negative"]) for r in rows
    ) != Counter({(v, s): 4 for v in PAST for s in (False, True)}):
        raise ValueError("wrong evidence inventory")
    bank = _read(rows, TRIPLE, confirmation=confirmation)
    bound, texts, span_log = _bind(folder, weights, bank)
    vectors, return_log = _checked(folder, "wreturn", texts)
    cache = Frozen(vectors)
    fresh = {}
    for name, records in bank.items():
        fresh[name] = {
            "direct": _split(rows, _direct(records), TRIPLE),
            "bound": _split(rows, bound[name], TRIPLE),
            "passive": _split(rows, _receive(bound[name], cache), TRIPLE),
        }
    checks = gates(fresh, confirmation=confirmation)
    historical = {
        name: _split(development, _direct(records), PAIR)
        for name, records in _read(development, PAIR, confirmation=confirmation).items()
    }
    report = {
        "fresh": fresh,
        "development_direct": historical,
        "checks": checks,
        "passed": all(checks.values()),
        "inputs": {
            "warrants": sha(folder / "warrants.json"),
            "attribution": sha(folder / "attribution.json"),
            "wspan": len(_sources(bank)),
            "wreturn": len(texts),
            "wspan_sha256": _fingerprint(span_log),
            "wreturn_sha256": _fingerprint(return_log),
        },
    }
    if confirmation == "q65e":
        # Check source attribution locally, keeping batch identities private.
        from q65e_panel import ROOT

        archive = load(ROOT / "inventory.json")["archive"]
        for key in ("warrants", "attribution"):
            if report["inputs"][key] != archive[key + ".json"]:
                raise ValueError("evidence input mismatch")
        report["inputs"] = {k: report["inputs"][k] for k in ("wspan", "wreturn")}
    save(folder / "warrants-results.json", report)
    return report
