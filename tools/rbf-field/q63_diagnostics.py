"""Exploratory decompositions after reading primary and phrase-order scores."""

from collections import Counter, defaultdict

from q55_freeze import digest
from q55b_generate import parse
from q63_panel import ROOT
from q63_run import frozen


def examine(folder=ROOT):
    captions = [parse(t) for t in frozen(folder, "captions")]
    menus = frozen(folder, "menu")
    primary = frozen(folder, "picks")
    edited = frozen(folder, "order-picks")["choices"]
    errors = defaultdict(Counter)
    split = defaultdict(Counter)
    for r in frozen(folder, "panel"):
        k = digest(r["text"])
        m = [captions[j] for j in menus[k]]
        if not m:
            continue
        g = r["gold"]
        if r["noise"] != "clean":
            for arm in ("q62b_13", "q62b_29", "plain_29", "q63_29"):
                choice = m[primary[k][arm]]
                c = errors[arm]
                if choice["verb"] == g["verb"]:
                    c["verb_correct"] += 1
                elif choice["verb"] == r["proposal"]:
                    c["proposal"] += 1
                else:
                    c["third_verb"] += 1
                if choice != g:
                    diff = [f for f in g if choice[f] != g[f] and f != "recipient"]
                    c["+".join(sorted(diff))] += 1
        if k in edited:
            group = "alone" if r["noise"] == "clean" else "competing"
            for arm in ("q56_29", "matched_29", "q62b_29", "q63_29"):
                a, b = [m[bank[k][arm]] for bank in (primary, edited)]
                crossed = dict(a, actor=b["actor"], recipient=b["recipient"])
                if crossed not in m:
                    raise ValueError("unavailable hybrid")
                c = split[group + "_" + arm]
                c["before"] += a == g
                c["after"] += b == g
                c["new_roles_only"] += crossed == g
                c["repairs"] += a != g and crossed == g
                c["losses"] += a == g and crossed != g
    return {"errors": dict(errors), "crossed": dict(split)}
