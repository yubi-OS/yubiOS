"""Source-only identity of two English event mentions.

The classifier sees neither the event fields nor the other views of a report.
The grammar and references were designed with the Q62 triplets available for
development. An identity proposal never verifies either assertion.
"""

import re
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

import numpy as np
import q62_context as context
import q62_identity as local
from q53_data import load

LABELS = local.LABELS
READERS = ("joint", "local", "q63")
RIDGE = 0.25
MARGIN = 0.25
# Event vocabulary includes the nominal forms of the six transfer predicates.
EVENT = (
    r"(?:(?:event|transaction|transfer|exchange|loan|sale|payment|gift|handoff|"
    r"hand[- ]?over|shipment|mailing|dispatch|demonstration|showing|action|act|"
    r"occurrence|occasion|incident|deal|donation|presentation|sending|lending|"
    r"giving|remittance|purchase|posting|movement|consignment|operation|"
    r"instance|episode)s?|dispatches|deliver(?:y|ies))"
)
# In 'the same transfer form', 'transfer' modifies the head noun.
RECORD = (
    r"(?:(?:record|account|report|file|form|slip|log|register|ledger|note|"
    r"statement|entry|description|document|receipt|code|number|date|reference|"
    r"witness|sender|recipient|item|type|method|request|order|claim|story|"
    r"window|time|location|amount|detail|route|sheet|label|name|address|day|"
    r"status|notice|clerk|confirmation|case|template|plan|person|team|line|"
    r"ticket|id|identifier|copy|book|version|page)s?|entries|copies|stories)"
)
CUE = (
    r"same|single|one|1|identical|that very|this very|original|previous|earlier|"
    r"shared|common|sole|first|different|separate|distinct|second|new|another|"
    r"independent|later|unrelated|two|2|additional|repeat|subsequent|further|"
    r"successive|extra|other|fresh|another such"
)
MOD = r"(?:individual|actual|underlying|physical|specific|recorded|reported|alleged|disputed|proposed|planned|purported|real|documented|confirmed|shared|completed|particular|scheduled|distinct|separate)"
HEAD = rf"(?:(?P<event>{EVENT})(?=\b)(?:[- ]+(?P<suffix>{RECORD}))?|(?P<report>{RECORD}))\b"
NOMINAL = re.compile(rf"\b(?P<cue>{CUE})\s+(?:{MOD}\s+){{0,3}}{HEAD}")
PREDICATE = re.compile(
    rf"\b{HEAD}\s+(?:are|were|remain|proved to be)\s+(?:the |entirely |quite )?(?P<cue>separate|different|distinct|unrelated|independent|identical|same)\b"
)
# Bare 'that' can introduce a clause. Require a reference construction.
ANAPHOR = re.compile(
    rf"\b(?:of|about|to|concerns?|describes?|confirms?|recounts?|retells?|restates?)\s+(?P<cue>that|this)\s+{HEAD}"
)
UNCERTAIN = re.compile(
    r"\?|\b(?:if|or|whether|perhaps|possibly|possible|potentially|maybe|may|"
    r"could|might|would|unclear|uncertain|unknown|unresolved|ambiguous|unsure|"
    r"cannot|unable|uncertainty|doubt\w*|guess\w*|unverified|unconfirmed|unproven|"
    r"undetermined|unidentified|inconclusive|question\w*|unspecified|"
    r"suppos\w*|wonder\w*|suggest\w*|denies|denied|false|unlikely|allegedly|"
    r"lack\w*|without|neither|no|not|never|\w+n['’]t)\b"
)
# Exemplar fragments supplement the prior phrases. Cue polarity is fitted,
# including counterexamples where the grammatical head is a record.
REFERENCE = {
    "same": (
        "the two accounts refer to that delivery",
        "a redescription of this transaction",
        "that very payment",
        "this very delivery",
        "one shared event",
        "a shared transfer",
        "the sole incident",
        "a common event",
        "1 exchange",
    ),
    "distinct": (
        "a further dispatch",
        "an extra exchange",
        "a fresh transfer",
        "another such delivery",
        "successive transfers",
        "2 transactions",
    ),
    "unknown": (
        "the first event",
        "the other transaction",
        "an earlier loan",
        "a previous transfer",
        "a second report",
        "the events",
    ),
}


def _cues(text):
    if UNCERTAIN.search(text):
        return set()
    result = set()
    for pattern in (NOMINAL, ANAPHOR, PREDICATE):
        for match in pattern.finditer(text):
            event = bool(match["event"] and not match["suffix"])
            # One event *per record* is not a total count.
            if re.match(r"\s+(each|per|apiece)\b", text[match.end() :]):
                continue
            result.add((match["cue"], event))
    return result


def _features(cue, event):
    return {"bias", str(event), cue, f"{event}:{cue}"}


@lru_cache(maxsize=1)
def _fit():
    rows = []
    for i, label in enumerate(LABELS):
        for sample in context.REFERENCES[label] + local.EXTRA[label] + REFERENCE[label]:
            for cue, event in sorted(_cues(sample)):
                rows.append((_features(cue, event), i))
                if event:
                    rows.append((_features(cue, False), LABELS.index("unknown")))
    cols = sorted(set.union(*(x for x, _ in rows)))
    x = np.array([[float(c in f) for c in cols] for f, _ in rows])
    y = np.eye(len(LABELS))[[j for _, j in rows]]
    weights = np.linalg.solve(x.T @ x + RIDGE * np.eye(len(cols)), x.T @ y)
    return cols, weights, len(rows)


def predict(text, mentions):
    """Return an unverified relation. 'none' means two mentions were unavailable."""
    if len(mentions) != 2:
        return "none"
    (a, b), (c, d) = [m["span"] for m in mentions]
    if not 0 <= a < b <= c < d <= len(text):
        raise ValueError("invalid mention spans")
    # A separator prevents manufacturing a reference by concatenating fragments.
    residual = " | ".join((text[:a], text[b:c], text[d:])).lower()
    residual = " ".join(residual.split())
    cols, weights, _ = _fit()
    votes = set()
    for cue, event in sorted(_cues(residual)):
        features = _features(cue, event)
        if f"{event}:{cue}" not in cols:
            continue
        scores = [int(c in features) for c in cols] @ weights
        order = np.argsort(scores)
        label = LABELS[order[-1]]
        if label != "unknown" and scores[order[-1]] - scores[order[-2]] >= MARGIN:
            votes.add(label)
    return votes.pop() if len(votes) == 1 else "unknown"


def _score(rows, reader):
    groups = defaultdict(list)
    c = Counter()
    for row in rows:
        gold, guess = row["identity"], row[reader]
        groups[row["group"]].append(guess == gold)
        c["correct"] += guess == gold
        c["segmentation_failures"] += guess == "none"
        c["abstentions"] += guess == "unknown"
        c["correct_unknown"] += gold == guess == "unknown"
        c["determinate_targets"] += gold != "unknown"
        c["correct_calls"] += guess == gold != "unknown"
        called = guess in ("same", "distinct")
        c["calls"] += called
        c["wrong_calls"] += called and guess != gold
        c["false_resolutions"] += called and gold == "unknown"
        c["reversed_links"] += called and guess != gold and gold != "unknown"
    c["full_triplets"] = sum(all(g) for g in groups.values())
    return dict(c, coverage=c["calls"] / len(rows))


def evaluate(path):
    """Each group supplies one of each identity. No grouped inference."""
    model = context.fit()
    baseline = local.relation_model()
    rows = []
    groups = defaultdict(list)
    for i, r in enumerate(load(Path(path))):
        group = r.get("group", r.get("block"))
        if group is None:
            raise ValueError("missing group")
        text = r["text"]
        out = context.infer(model, text)
        mentions = out["mentions"]
        groups[group].append(r["identity"])
        rows.append(
            {
                "index": i,
                "group": group,
                "identity": r["identity"],
                "mentions": len(mentions),
                "joint": out["identity"],
                "local": local.relation(baseline, text, mentions),
                "q63": predict(text, mentions),
            }
        )
    if not rows or any(sorted(g) != sorted(LABELS) for g in groups.values()):
        raise ValueError("expected complete triplets")
    cols, _, n = _fit()
    return {
        "n": len(rows),
        "groups": len(groups),
        "fit": {"rows": n, "columns": len(cols), "ridge": RIDGE, "margin": MARGIN},
        "scores": {name: _score(rows, name) for name in READERS},
        "rows": rows,
    }
