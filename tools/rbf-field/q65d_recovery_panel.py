"""Fresh full comparison of the fixed confirmation selector and revised source scope."""

import q65d_confirm_panel as prior
from q53_data import load
from q55_frames import PAST
from q55b_generate import PART
from q65_panel import FAMILIES, signature

ROOT = prior.ROOT.parent / "recovery"
SIZES = prior.SIZES
ARCHIVES = (*prior.ARCHIVES, "confirmation.json", "second-warrants.json")
SEED = 6509342


def history(folder):
    old, seen = prior.history(folder)
    for r in load(folder / "confirmation.json"):
        old.add(r["text"])
        seen.update(map(signature, r["facts"]))
    for r in load(folder / "second-warrants.json"):
        old.update(r[k] for k in prior.CONDITIONS)
        seen.add(signature(r["fact"]))
    return old, seen


def _statement(f, group, form):
    a, b, n, t, v = (f[k] for k in ("actor", "recipient", "count", "item", "verb"))
    active = "did not " + v if f["negative"] else PAST[v]
    part = ("not " if f["negative"] else "") + PART[v]
    return (
        (
            f"{a}, the branch director, {active} {b} the {n} {t}.",
            f"To {b}, {a} {active} those {n} {t} on Monday.",
            f"The warehouse record confirms that {b} was {part} {n} {t} by {a}.",
            f"The {n} {t} were {part} by {a} to {b}, as the journal shows.",
        ),
        (
            f"{b} was {part} {n} {t} by {a}, as the ledger confirms.",
            f"The office log shows that {n} {t} were {part} to {b} by {a}.",
            f"To {b}, {a} {active} {n} {t} on Friday afternoon.",
            f"{a}, the district manager, {active} the {n} {t} to {b}.",
        ),
    )[FAMILIES.index(group)][form]


def _views(statement, group, other, item, before):
    yield "clean", statement
    for view, adv in (("neutral", ("finally", "also")), ("cue", ("never", "not"))):
        background = (
            f"The request to {other} further {item} {adv[0]} reached the committee."
            if group == "request"
            else f"The board did {adv[1]} consider a plan to {other} more {item}."
        )
        yield (
            view,
            " ".join([background, statement] if before else [statement, background]),
        )


def _guard(clause, j):
    return (
        f"Has the manager verified whether {clause}?",
        f"There is no proof that {clause}.",
        f"The neighbours suspect that {clause}.",
        f"Suppose for argument's sake that {clause}.",
    )[j]


def controlled(folder):
    return prior.controlled(
        folder,
        seed=SEED,
        history_fn=history,
        previous_file="confirmation.json",
        statements=_statement,
        views=_views,
        rotation=3,
        guard_fn=_guard,
        prefix="dr",
        bridge=" The signed ledger also confirms that ",
    )


def rows(folder):
    return list(controlled(folder)) + load(folder / "blind.json")


def inventory(folder):
    prior.inventory(
        folder, make_rows=rows, history_fn=history, archives=ARCHIVES, seed=SEED
    )


def prepare(folder):
    import q65d_recovery

    prior.prepare(folder, make_rows=rows, source=q65d_recovery)
