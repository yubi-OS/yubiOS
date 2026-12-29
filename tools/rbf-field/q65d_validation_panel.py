"""Fresh full comparison of the two-margin exception and fixed recovery scope."""

import q65d_confirm_panel as prior
import q65d_recovery_panel as earlier
from q53_data import load
from q55_frames import PAST
from q55b_generate import PART
from q65_panel import FAMILIES, signature

ROOT = prior.ROOT.parent / "validation"
SIZES = prior.SIZES
ARCHIVES = (*earlier.ARCHIVES, "recovery.json", "third-warrants.json")
SEED = 6510342


def history(folder):
    old, seen = earlier.history(folder)
    for r in load(folder / "recovery.json"):
        old.add(r["text"])
        seen.update(map(signature, r["facts"]))
    for r in load(folder / "third-warrants.json"):
        old.update(r[k] for k in prior.CONDITIONS)
        seen.add(signature(r["fact"]))
    return old, seen


def _statement(f, group, form):
    a, b, n, t, v = (f[k] for k in ("actor", "recipient", "count", "item", "verb"))
    active = "did not " + v if f["negative"] else PAST[v]
    part = ("not " if f["negative"] else "") + PART[v]
    return (
        (
            f"{a}, the team leader, {active} {b} the {n} {t}.",
            f"To {b}, {a} {active} those {n} {t} on Wednesday.",
            f"The dispatch log confirms that {b} was {part} {n} {t} by {a}.",
            f"The {n} {t} were {part} by {a} to {b}, according to the official log.",
        ),
        (
            f"{b} was {part} {n} {t} by {a}, as the shipping register confirms.",
            f"The dispatch record shows that {n} {t} were {part} to {b} by {a}.",
            f"To {b}, {a} {active} {n} {t} on Tuesday morning.",
            f"{a}, the depot manager, {active} the {n} {t} to {b}.",
        ),
    )[FAMILIES.index(group)][form]


def _views(statement, group, other, item, before):
    yield "clean", statement
    for view, adv in (("neutral", ("eventually", "also")), ("cue", ("never", "not"))):
        background = (
            f"The request to {other} additional {item} {adv[0]} reached the board."
            if group == "request"
            else f"The committee did {adv[1]} discuss a proposal to {other} more {item}."
        )
        yield (
            view,
            " ".join([background, statement] if before else [statement, background]),
        )


def _guard(clause, j):
    return (
        f"Has the auditor established whether {clause}?",
        f"There is no evidence that {clause}.",
        f"The porters suspect that {clause}.",
        f"Imagine for a moment that {clause}.",
    )[j]


def controlled(folder):
    return prior.controlled(
        folder,
        seed=SEED,
        history_fn=history,
        previous_file="recovery.json",
        statements=_statement,
        views=_views,
        rotation=0,
        guard_fn=_guard,
        prefix="dv",
        bridge=" The official record also shows that ",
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
