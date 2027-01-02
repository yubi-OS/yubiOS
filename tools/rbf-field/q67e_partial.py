"""Q67e post hoc mention-only projection. No corpus, parse or learned weights at inference."""

import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

# Fixed diagnostic vocabulary, including the receipt control.
FORMS = {
    "send": "send sends sending sent",
    "lend": "lend lends lending lent",
    "mail": "mail mails mailing mailed",
    "give": "give gives giving gave given",
    "sell": "sell sells selling sold",
    "show": "show shows showing showed shown",
    "receive": "receive receives receiving received",
}
LEXICON = {w: lemma for lemma, words in FORMS.items() for w in words.split()}


def _words(source):
    return frozenset(source.split())


PARTICIPLES = _words("sent lent mailed given sold shown received")
BE = _words("be been being am is are was were get gets got gotten")
AUX = BE | _words(
    "has have had will would may might can could shall should must do did does"
)
MODIFIERS = _words("not n't never also just still already only even yet")
PRONOUN = _words(
    "i me you he him she we us it they them someone somebody everyone nobody"
)
DET = _words(
    "a an the my our your his her its their some each many several more all these those this"
)
BOUNDARY = (
    AUX
    | MODIFIERS
    | set(LEXICON)
    | _words(
        """to from by at for in on of into with over under as after before since through up down out off
    back about during against between and but or nor if when while because that who whom whose which
    what where how whether than then there here now said says say reported reports told wants wanted
    plans planned intends decided agreed expects expected asked"""
    )
)
FIELDS = ("actor", "recipient", "item")


def _nominal(words, start, step):
    """Maximal contiguous, bounded chunk. Return a half-open token range or abstain."""
    i = start
    while 0 <= i < len(words):
        w = words[i]
        if w.casefold() in BOUNDARY or not re.fullmatch(r"[\w$%][\w.$%'-]*", w):
            break
        i += step
    a, b = (start, i) if step == 1 else (i + 1, start + 1)
    return (a, b) if 0 < b - a <= 8 else None


def _dative(words, chunk):
    """Require a visible boundary before the second phrase."""
    if not chunk:
        return None, None
    a, b = chunk
    if b - a < 2:
        return None, chunk
    if words[a].casefold() in PRONOUN:
        i = a + 1
    else:
        i = next(
            (
                j
                for j in range(a + 1, b)
                if words[j].casefold() in DET or words[j][0].isdigit()
            ),
            b,
        )
        # "her a gift" is unambiguous, "her gift" is not.
        if i == b or (words[a].casefold() in DET - {"her"} and i == a + 1):
            return None, chunk
        # A name or a determiner-led phrase can introduce a recipient.
        if words[a].casefold() not in DET and not words[a][0].isupper():
            return None, chunk
    return (a, i), (i, b)


def _mention(words, lower, i, verb):
    j = i - 1
    passive = False
    while j >= 0 and lower[j] in AUX | MODIFIERS:
        passive |= lower[j] in BE
        j -= 1
    passive = passive and lower[i] in PARTICIPLES
    # An infinitive marker or preceding PP cannot supply a subject by itself.
    left = _nominal(words, j, -1)
    if (
        left
        and left[0] > 0
        and lower[left[0] - 1]
        in {"by", "to", "from", "for", "in", "of", "with", "at", "on"}
    ):
        left = None
    right = _nominal(words, i + 1, 1)
    if (
        i + 1 < len(words)
        and right is None
        and lower[i + 1] not in BOUNDARY
        and lower[i + 1][0].isalnum()
    ):
        return "unresolved", {}
    # Limit endpoint phrases to immediately following to/from/by complements.
    pp = {}
    k = right[1] if right else i + 1
    for _ in range(2):
        if k >= len(words) or lower[k] not in {"by", "from", "to"} or lower[k] in pp:
            break
        arg = _nominal(words, k + 1, 1)
        if not arg:
            break
        if lower[k] == "to" and lower[k + 1] in {
            "be",
            "have",
            "do",
            "make",
            "take",
            "get",
            "meet",
            "go",
            "see",
            "pay",
            "buy",
        }:
            break
        pp[lower[k]] = arg
        k = arg[1]
    if verb == "receive":
        if passive:
            return "receipt_passive", {
                "actor": pp.get("from"),
                "recipient": pp.get("by"),
                "item": left,
            }
        return "receipt", {"actor": pp.get("from"), "recipient": left, "item": right}
    if passive:
        if right and "to" not in pp:
            return "recipient_passive", {
                "recipient": left,
                "item": right,
                "actor": pp.get("by"),
            }
        return "item_passive", {
            "item": left if "to" in pp else None,
            "recipient": pp.get("to"),
            "actor": pp.get("by"),
        }
    if "by" in pp and lower[i] in PARTICIPLES and not right:
        # A reduced or otherwise ambiguous passive. Never infer that the left noun sent it.
        return "unresolved", {}
    if "to" in pp:
        return "to", {
            "actor": left if right else None,
            "item": right,
            "recipient": pp["to"],
        }
    recipient, item = _dative(words, right)
    return "dative" if recipient else "direct", {
        "actor": left if right else None,
        "item": item,
        "recipient": recipient,
    }


def infer(text):
    """Propose substrings for lexical mentions only. Never emit a fact or fill a missing field."""
    tokens = list(re.finditer(r"\S+", text))
    words = [t.group() for t in tokens]
    lower = [w.casefold() for w in words]
    trace = []
    for i, w in enumerate(lower):
        if w not in LEXICON:
            continue
        verb = LEXICON[w]
        pattern, chunks = _mention(words, lower, i, verb)
        spans = {
            k: [tokens[c[0]].start(), tokens[c[1] - 1].end()]
            for k, c in chunks.items()
            if c
        }
        trace.append(
            {
                "span": list(tokens[i].span()),
                "verb": verb,
                "pattern": pattern,
                "role_spans": spans,
                "roles": {k: text[a:b] for k, (a, b) in spans.items()},
            }
        )
    return trace


def _index(text, trace):
    preds = {}
    for p in trace:
        a, b = p["span"]
        if (
            not 0 <= a < b <= len(text)
            or LEXICON.get(text[a:b].casefold()) != p["verb"]
        ):
            raise ValueError("invalid trigger")
        key = (a, b, p["verb"])
        if (
            key in preds
            or not p["roles"].keys() <= set(FIELDS)
            or p["role_spans"].keys() != p["roles"].keys()
        ):
            raise ValueError("ambiguous trigger or invalid fields")
        for role, (u, v) in p["role_spans"].items():
            if not 0 <= u < v <= len(text) or text[u:v] != p["roles"][role]:
                raise ValueError("role has no basis in surface text")
        preds[key] = p
    return preds


def _measure(target, pred):
    """Every visible role has exactly one outcome. Unmarked fields are unscored."""
    from q67e_propbank import _norm

    roles = pred["roles"] if pred else {}
    visible = {k for k in FIELDS if target["roles"][k]}
    hit = {k for k in roles if _norm(roles[k]) in target["roles"][k]}
    scored = visible & roles.keys()
    c = Counter(
        records=1,
        unresolved=int(target["span"] is None),
        linked=int(pred is not None),
        any_role=int(bool(roles)),
        visible=len(visible),
        emitted=len(roles),
        scored=len(scored),
        unmarked_emitted=len(roles) - len(scored),
        matches=len(hit),
        mismatches=len(scored - hit),
        abstentions=len(visible - scored),
    )
    for key, group in [
        *((k, {k}) for k in FIELDS),
        ("direction", {"actor", "recipient"}),
        ("triple", set(FIELDS)),
    ]:
        labeled = group <= visible
        emitted = group <= roles.keys()
        c[key + "_visible"] = int(labeled)
        c[key + "_emitted"] = int(emitted)
        c[key + "_unscored"] = int(emitted and not labeled)
        c[key + "_matches"] = int(group <= hit)
        c[key + "_mismatches"] = int(labeled and emitted and not group <= hit)
        c[key + "_abstentions"] = int(labeled and not emitted)
    return c


def score(root, traces):
    """Score only after inference. Count candidate anchors once and propositions separately."""
    from q67e_propbank import _data

    rows, meta = _data(root)
    candidates, totals = Counter(), Counter()
    verbs, patterns = defaultdict(Counter), defaultdict(Counter)
    for (row, targets), trace in zip(rows, traces, strict=True):
        index = _index(row["text"], trace)
        linked = set()
        candidates["sentences"] += 1
        candidates["lexical_candidates"] += len(index)
        candidates["emitted_roles"] += sum(len(p["roles"]) for p in trace)
        for target in targets:
            key = (*target["span"], target["verb"]) if target["span"] else None
            pred = index.get(key)
            if pred:
                linked.add(key)
            c = _measure(target, pred)
            totals.update(c)
            verbs[target["verb"]].update(c)
            patterns[pred["pattern"] if pred else "unlinked"].update(c)
        candidates["linked_anchors"] += len(linked)
        candidates["unscored_candidates"] += len(index) - len(linked)
        candidates["unscored_candidate_roles"] += sum(
            len(p["roles"]) for k, p in index.items() if k not in linked
        )
    return {
        "intake": meta,
        "candidates": candidates,
        "propositions": totals,
        "by_verb": dict(verbs),
        "by_pattern": dict(patterns),
    }


def run(root):
    from q67e_propbank import load

    traces = [infer(s["text"]) for s in load(root)]
    return score(root, traces)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.root), indent=2, sort_keys=True))
