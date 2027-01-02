"""Score only a complete locked run. Preserve every known failure and abstention."""

from collections import Counter, defaultdict
from functools import lru_cache

import q65_source
from q53_data import load, save, sha
from q55_freeze import digest
from q55b_generate import parse
from q61_sources import carrier
from q63_predicate import checked
from q64_score import evaluate
from q64b_panel import accepted
from q64b_score import paired
from q65_panel import FAMILIES, TYPES, history, signature
from q65_recount import recount
from q65_run import (
    B_TRIALS,
    C_TRIALS,
    CONFIRM,
    D_CONFIRM,
    D_RECOVERY,
    D_TRIALS,
    D_VALIDATE,
    DEFAULT,
    FINAL,
    Q65B,
    Q65C,
    Q65D,
    Q65E,
    frozen,
)


def record(folder, *, guarded=False, trial=DEFAULT):
    rows = frozen(folder, "panel", guarded, trial=trial)
    meta = frozen(folder, "lists", guarded, trial=trial)
    choices = frozen(folder, "choices", guarded, trial=trial)
    design = frozen(folder, "design", guarded, trial=trial)
    for name, h in (
        ("menu", meta["menu"]),
        ("captions", meta["captions"]),
        ("picks", choices["picks"]),
        ("cuts", design["cuts"]),
        ("lists", choices["lists"]),
    ):
        if sha(folder / (name + ".json")) != h:
            raise ValueError("changed " + name)
    if choices["arms"] != list(trial.arms) or choices.get("variant") != (
        trial.target if trial in B_TRIALS else "guarded" if guarded else None
    ):
        raise ValueError("unregistered reader order")
    if trial in B_TRIALS:
        if trial == Q65E:
            import q65e_reader as reader
        elif trial == D_VALIDATE:
            import q65d_dual_reader as reader
        elif trial in (D_CONFIRM, D_RECOVERY):
            import q65d_confirm_reader as reader
        elif trial == Q65D:
            import q65d_reader as reader
        elif trial == FINAL:
            import q65c_final_reader as reader
        elif trial in (Q65C, CONFIRM):
            import q65c_reader as reader
        else:
            import q65b_reader as reader

        fit = trial.root / "fit.json"
        weights = load(Q65B.root / "fit.json")
        if (
            choices["fit"] != sha(fit)
            or choices["code"] != sha(reader.__file__)
            or (trial == Q65B and choices["code"] != weights["reader"])
            or choices["model"] != weights["base"]
            or sha(Q65B.root / "q65b.npz") != weights["model"]
        ):
            raise ValueError("changed Q65-family reader or fit")
    cuts, captions, menus, picks = [
        load(folder / (k + ".json")) for k in ("cuts", "captions", "menu", "picks")
    ]
    if (
        set(menus) != set(picks)
        or len(menus) != meta["observations"]
        or sorted(set(captions), key=digest) != captions
    ):
        raise ValueError("invalid menu or picks")
    bank = {}
    read = lru_cache(maxsize=None)(parse)
    for k, indices in menus.items():
        if any(type(j) is not int or not 0 <= j < len(captions) for j in indices):
            raise ValueError("out of range caption")
        offered = [read(captions[j]) for j in indices]
        if offered:
            checked(
                [{"text": captions[j], "frame": read(captions[j])} for j in indices]
            )
        if (len(offered), len(picks[k])) not in ((0, 0), (29, len(trial.arms))):
            raise ValueError("wrong selection count")
        win = {}
        for arm, j in zip(trial.arms, picks[k]):
            if type(j) is not int or not 0 <= j < (9 if arm in trial.narrow else 29):
                raise ValueError("wrong menu width")
            win[arm] = offered[j]
        bank[k] = {"offered": offered, "frames": win}
    required = set()
    for r in rows:
        text = r["text"]
        k = digest(text)
        trace = cuts[k]
        spans = {"old": trace["old"]}
        for name, field in (("new", "trace"), ("prior", "prior")):
            events = accepted(trace[field])
            spans[name] = [m["span"] for m in events]
            r[name + "_facts"] = [m["frame"] for m in events]
        r["branches"] = {
            name: [digest(carrier(text, *b)) for b in bounds]
            for name, bounds in spans.items()
        }
        r["branches"]["whole"] = [k]
        for ids in r["branches"].values():
            required.update(ids)
    if required != bank.keys() or len(cuts) != len(rows):
        raise ValueError("missing branches")
    return rows, bank


def groups(rows, *, guarded=False, trial=DEFAULT, folder=None):
    for family in FAMILIES:
        rs = [r for r in rows if r["type"] == family]
        yield family, [r for r in rs if r["view"] != "clean"]
        for view in ("clean", "cue", "neutral"):
            yield family + "_" + view, [r for r in rs if r["view"] == view]
    for name in (*TYPES, "two", "guard"):
        yield name, [r for r in rows if r["type"] == name]
    authored = [r for r in rows if r["type"] in ("single", "dual", "empty")]
    yield "authored", authored
    if trial in B_TRIALS:
        if trial in C_TRIALS:
            import q65c_panel as panel
        else:
            import q65b_panel as panel

        for name, flag in (("single_competition", True), ("single_clean", False)):
            yield (
                name,
                [
                    r
                    for r in authored
                    if r["type"] == "single" and r["competition"] == flag
                ],
            )
        for name, flag in (("new_dyads", True), ("reused_dyads", False)):
            yield (
                name,
                [
                    r
                    for r in rows
                    if r["type"] in FAMILIES
                    and r["view"] != "clean"
                    and r["new_dyad"] == flag
                ],
            )
        if trial in (CONFIRM, FINAL, *D_TRIALS, Q65E):
            if trial == Q65E:
                import q65e_panel as extended
            elif trial == D_VALIDATE:
                import q65d_validation_panel as extended
            elif trial == D_RECOVERY:
                import q65d_recovery_panel as extended
            elif trial == D_CONFIRM:
                import q65d_confirm_panel as extended
            elif trial == Q65D:
                import q65d_panel as extended
            elif trial == FINAL:
                import q65c_final_panel as extended
            else:
                import q65c_confirm_panel as extended
            seen = extended.history(folder)[1]
        else:
            seen = panel.history()[1]
    else:
        seen = history()[1]
    if guarded:
        import q65_panel

        seen = seen | {signature(f) for r in q65_panel.rows() for f in r["facts"]}
    yield (
        "unseen_facts",
        [
            r
            for r in authored
            if r["facts"] and all(signature(f) not in seen for f in r["facts"])
        ],
    )


def whole(r, bank, arm):
    score = evaluate(r, bank, "whole", arm)
    if arm in Q65E.narrow and arm != "stock":
        score["feedback"] = 9 * score["returned"]
        score["offered"] = int(
            len(r["facts"]) == 1
            and r["facts"][0] in bank[digest(r["text"])]["offered"][:9]
        )
    return score


def prediction(r, bank, method):
    if method == "direct":
        return r["new_facts"]
    key = method if method in ("old", "prior") else "new"
    spans = r["branches"][key]
    if method in ("bound", "prior"):
        return [
            f if f in bank[s]["offered"] else None
            for s, f in zip(spans, r[key + "_facts"], strict=True)
        ]
    return [bank[s]["frames"].get("q64" if method == "old" else method) for s in spans]


def source(r, bank, method):
    fs = prediction(r, bank, method)
    n = sum(bool(f) for f in fs)
    return {
        "n": 1,
        "exact": int(fs == r["facts"]),
        "false_alarm": int(not r["facts"] and bool(n)),
        "emitted": n,
        "unsupported": len(fs) - n,
        "absent": max(0, len(r["facts"]) - n),
    }


def compare(rs, bank, before, after, metric="exact", path=whole):
    return paired(
        rs,
        lambda r: path(r, bank, before)[metric],
        lambda r: path(r, bank, after)[metric],
    )


def reversals(rs, bank, arm):
    pairs = defaultdict(list)
    for r in rs:
        pairs[r["block"], r["form"], r["facts"][0]["negative"], r["view"]].append(
            whole(r, bank, arm)
        )
    if not all(len(p) == 2 for p in pairs.values()):
        raise ValueError("unpaired observations")
    return {
        m: sum(all(o[m] for o in p) for p in pairs.values())
        for m in ("direction", "negative", "verb", "exact", "offered")
    }


def agree(test, independent):
    for key in ("gain", "repairs", "losses", "two_sided", "interval"):
        if test[key] != independent[key]:
            raise ValueError("independent comparison failed " + key)


def guard_regression(folder=None, *, guarded=False, trial=DEFAULT):
    from q64b_panel import rows

    if trial in B_TRIALS:
        if trial == Q65E:
            import q65e_source as reader
        elif trial in (D_RECOVERY, D_VALIDATE):
            import q65d_recovery as reader
        elif trial == D_CONFIRM:
            import q65d_complement as reader
        elif trial == Q65D:
            import q65d_source as reader
        elif trial in (CONFIRM, FINAL):
            import q65c_evidence as reader
        elif trial == Q65C:
            import q65c_source as reader
        else:
            import q65b_source as reader
    elif guarded:
        import q65_caution as reader
    else:
        reader = q65_source
    model = reader.fit()
    texts = [r["text"] for r in rows() if r["type"] in ("guard", "empty")]
    if guarded:
        import q65_panel

        texts.extend(
            r["text"] for r in q65_panel.rows() if r["type"] in ("guard", "empty")
        )
    if trial in B_TRIALS:
        for name in ("panel", "guarded-panel"):
            texts.extend(
                r["text"]
                for r in load(DEFAULT.root / (name + ".json"))
                if r["type"] in ("guard", "empty")
            )
    if trial in C_TRIALS:
        previous = load(folder / "old-evidence.json")
        if (
            sha(folder / "old-evidence.json")
            != load(Q65B.root / "scope-check.json")["challenge"]
        ):
            raise ValueError("changed Q65b evidence controls")
        texts.extend(
            r["text"]
            for r in load(Q65B.root / "panel.json") + previous
            if r["type"] in ("guard", "empty")
        )
    if trial in (CONFIRM, FINAL, *D_TRIALS, Q65E):
        for file, manifest, key in (
            ("previous.json", "inventory.json", "panel"),
            ("second.json", "scope-lock.json", "challenge"),
            ("third.json", "evidence-lock.json", "challenge"),
            *(
                [("joint.json", "confirmation/inventory.json", "panel")]
                if trial in (FINAL, *D_TRIALS, Q65E)
                else []
            ),
            *(
                [("final.json", "final/inventory.json", "panel")]
                if trial in (*D_TRIALS, Q65E)
                else []
            ),
        ):
            if sha(folder / file) != load(Q65C.root / manifest)[key]:
                raise ValueError("changed archived challenge")
            texts.extend(
                r["text"]
                for r in load(folder / file)
                if r["type"] in ("guard", "empty")
            )
    if trial in (D_RECOVERY, D_VALIDATE, Q65E):
        file = folder / "confirmation.json"
        if sha(file) != load(D_CONFIRM.root / "inventory.json")["panel"]:
            raise ValueError("changed confirmation panel")
        texts.extend(r["text"] for r in load(file) if r["type"] in ("guard", "empty"))
    if trial in (D_VALIDATE, Q65E):
        file = folder / "recovery.json"
        if sha(file) != load(D_RECOVERY.root / "inventory.json")["panel"]:
            raise ValueError("changed recovery panel")
        texts.extend(r["text"] for r in load(file) if r["type"] in ("guard", "empty"))
    if trial == Q65E:
        file = folder / "validation.json"
        if sha(file) != load(D_VALIDATE.root / "inventory.json")["panel"]:
            raise ValueError("changed validation panel")
        texts.extend(r["text"] for r in load(file) if r["type"] in ("guard", "empty"))
    if trial in (D_CONFIRM, D_RECOVERY, D_VALIDATE, Q65E):
        file = folder / "primary.json"
        if sha(file) != load(Q65D.root / "inventory.json")["panel"]:
            raise ValueError("changed primary panel")
        texts.extend(r["text"] for r in load(file) if r["type"] in ("guard", "empty"))
    return {
        "n": len(texts),
        "proposals": sum(bool(accepted(reader.infer(model, t))) for t in texts),
    }


def score(folder, *, guarded=False, trial=DEFAULT):
    from q65_replica import SIZES
    from q65b_panel import SIZES as B_SIZES

    target = trial.target

    data, bank = record(folder, guarded=guarded, trial=trial)
    audit = recount(
        folder,
        sizes=B_SIZES if trial in B_TRIALS else SIZES if guarded else None,
        q65b=trial == Q65B,
        q65c=trial in (Q65C, CONFIRM, FINAL),
        q65d=trial in D_TRIALS,
        q65e=trial == Q65E,
    )
    save(folder / "recount.json", audit)
    summary = {}
    tests = {}
    pairs = {}
    for name, rs in groups(data, guarded=guarded, trial=trial, folder=folder):
        result = {"whole": {}, "source": {}}
        for branch, fn, arms in (
            ("whole", whole, trial.arms),
            (
                "source",
                source,
                ("old", "stock", "q56", "nine", target, "prior", "bound", "direct"),
            ),
        ):
            for arm in arms:
                counts = Counter()
                for r in rs:
                    counts.update(fn(r, bank, arm))
                result[branch][arm] = counts
                ref = audit["counts"].get(name, {}).get(branch, {}).get(arm, {})
                if any(counts[k] != v for k, v in ref.items()):
                    raise ValueError(f"independent recount mismatch {name} {arm}")
        summary[name] = result
        if name not in FAMILIES:
            continue
        pairs[name] = {a: reversals(rs, bank, a) for a in trial.arms}
        tests[name] = {}
        for a in trial.arms[:-1]:
            tests[name][a] = {}
            for metric in ("exact", "direction", "negative", "verb", "offered"):
                z = compare(rs, bank, a, target, metric)
                if metric in ("exact", "direction"):
                    agree(z, audit["paired"][name][a][metric])
                tests[name][a][metric] = z
        tests[name]["nine_stock"] = {
            m: compare(rs, bank, "stock", "nine", m)
            for m in ("exact", "direction", "negative", "verb")
        }
        clean = [r for r in data if r["type"] == name and r["view"] == "clean"]
        tests[name]["clean"] = {
            a: compare(clean, bank, a, target) for a in trial.arms[:-1]
        }
        tests[name]["clean_nine"] = compare(clean, bank, "stock", "nine")
        if trial in B_TRIALS:
            tests[name]["nine_prior"] = {
                m: compare(rs, bank, "q65_nine", "nine", m)
                for m in ("exact", "direction", "negative", "verb")
            }
            for metric in ("exact", "direction"):
                agree(
                    tests[name]["nine_stock"][metric],
                    audit["paired"][name]["nine_stock"][metric],
                )
            for a in ("stock", "q56", "refit", "nine"):
                z = (
                    tests[name]["clean_nine"]
                    if a == "nine"
                    else tests[name]["clean"][a]
                )
                agree(z, audit["paired"][name]["clean"][a])
        if trial in (*D_TRIALS, Q65E):
            for prior in ("q65c", "q65d") if trial == Q65E else ("q65c",):
                label = "nine_" + prior
                tests[name][label] = {
                    m: compare(rs, bank, prior + "_nine", "nine", m)
                    for m in ("exact", "direction", "negative", "verb")
                }
                for metric in ("exact", "direction"):
                    agree(
                        tests[name][label][metric], audit["paired"][name][label][metric]
                    )
        tests[name]["source"] = {}
        for method in ("old", "stock", "prior", "direct"):
            z = compare(rs, bank, method, "bound", path=source)
            agree(z, audit["paired"][name]["source"][method])
            tests[name]["source"][method] = z
    prior_guards = guard_regression(folder, guarded=guarded, trial=trial)
    vector, keep, scope = {}, {}, {}
    for name in FAMILIES:
        z = tests[name]
        vector[name + "_nine"] = z["nine_stock"]["exact"]["pass_gain"]
        for a in ("stock", "q56", "refit"):
            vector[name + "_" + a] = z[a]["exact"]["pass_gain"]
            keep[name + "_" + a] = (
                min(z[a]["direction"]["interval"][0], z["clean"][a]["interval"][0])
                >= -0.02
            )
        keep[name + "_q64b"] = z["q64b"]["exact"]["gain"] >= 0
        keep[name + "_nine"] = (
            min(
                z["nine_stock"]["direction"]["interval"][0],
                z["clean_nine"]["interval"][0],
            )
            >= -0.02
        )
        scope[name] = z["source"]["old"]["pass_gain"]
    single = summary["single"]["whole"]
    vector["single"] = single["nine"]["exact"] > single["stock"]["exact"] and all(
        single[target]["exact"] > single[k]["exact"] for k in ("stock", "q56", "refit")
    )
    keep["single"] = single[target]["exact"] >= single["q64b"]["exact"]
    if trial in B_TRIALS:
        for arm, prior in (("nine", "q65_nine"), (target, "q65")):
            keep[arm + "_single_vs_q65"] = (
                single[arm]["exact"] >= single[prior]["exact"]
            )
            keep[arm + "_clean_vs_q65"] = (
                sum(
                    summary[f + "_clean"]["whole"][arm]["exact"]
                    - summary[f + "_clean"]["whole"][prior]["exact"]
                    for f in FAMILIES
                )
                >= 0
            )
    for name in ("single", "dual", "authored"):
        s = summary[name]["source"]
        scope[name] = s["bound"]["exact"] > s["old"]["exact"]
    s = summary["authored"]["source"]
    scope["matched_stock"] = s["bound"]["exact"] > s["stock"]["exact"]
    scope["prior"] = s["bound"]["exact"] >= s["prior"]["exact"]
    for name in ("guard", "empty"):
        scope[name] = not summary[name]["source"]["bound"]["false_alarm"]
    if trial in C_TRIALS:
        scope["pre_menu"] = all(
            not summary[key]["source"]["direct"]["false_alarm"]
            for key in ("guard", "empty")
        )
    scope["historical"] = prior_guards["proposals"] == 0
    report = {
        "counts": summary,
        "paired": tests,
        "reversals": pairs,
        "guard_regression": prior_guards,
        "vector": vector,
        "preservation": keep,
        "source": scope,
    }
    save(folder / "results.json", report)
    return report
