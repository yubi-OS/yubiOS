"""Fresh full comparison of Q65e construction and testimony inference."""

import q65d_confirm_panel as prior
import q65d_validation_panel as earlier
from q53_data import load
from q55_frames import PAST
from q55b_generate import PART
from q65_panel import FAMILIES, signature

ROOT = prior.ROOT.parents[1] / "q65e"
SIZES = prior.SIZES
ARCHIVES = (*earlier.ARCHIVES, "validation.json", "fourth-warrants.json")
SEED = 6511342


def history(folder):
    old, seen = earlier.history(folder)
    for r in load(folder / "validation.json"):
        old.add(r["text"])
        seen.update(map(signature, r["facts"]))
    for r in load(folder / "fourth-warrants.json"):
        old.update(r[k] for k in prior.CONDITIONS)
        seen.add(signature(r["fact"]))
    return old, seen


def _statement(f, group, form):
    a, b, n, t, v = (f[k] for k in ("actor", "recipient", "count", "item", "verb"))
    active = "did not " + v if f["negative"] else PAST[v]
    part = ("not " if f["negative"] else "") + PART[v]
    return (
        (
            f"{a}, the shift manager, {active} {b} the {n} {t}.",
            f"To {b}, {a} {active} those {n} {t} on Saturday.",
            f"The delivery record confirms that {b} was {part} {n} {t} by {a}.",
            f"The {n} {t} were {part} by {a} to {b}, as the final audit shows.",
        ),
        (
            f"{b} was {part} {n} {t} by {a}, as the receipt confirms.",
            f"The daily register shows that {n} {t} were {part} to {b} by {a}.",
            f"To {b}, {a} {active} {n} {t} on Monday afternoon.",
            f"{a}, the warehouse clerk, {active} the {n} {t} to {b}.",
        ),
    )[FAMILIES.index(group)][(form + 1) % 4]


def _views(statement, group, other, item, before):
    yield "clean", statement
    for view, adv in (("neutral", ("finally", "also")), ("cue", ("never", "not"))):
        background = (
            f"The request to {other} more {item} {adv[0]} reached the director."
            if group == "request"
            else f"The trustees did {adv[1]} review a proposal to {other} extra {item}."
        )
        yield (
            view,
            " ".join([background, statement] if before else [statement, background]),
        )


def _guard(clause, j):
    return (
        f"Has the supervisor verified whether {clause}?",
        f"There is no proof that {clause}.",
        f"The visitors suspect that {clause}.",
        f"Suppose for the sake of argument that {clause}.",
    )[j]


def controlled(folder):
    return prior.controlled(
        folder,
        seed=SEED,
        history_fn=history,
        previous_file="validation.json",
        extra_history=("confirmation.json", "recovery.json"),
        statements=_statement,
        views=_views,
        rotation=1,
        guard_fn=_guard,
        prefix="qe",
        bridge=" The final register also shows that ",
    )


def rows(folder):
    return list(controlled(folder)) + load(folder / "blind.json")


def inventory(folder):
    prior.inventory(
        folder, make_rows=rows, history_fn=history, archives=ARCHIVES, seed=SEED
    )


def prepare(folder):
    import q65e_source

    prior.prepare(folder, make_rows=rows, source=q65e_source)
