"""Handwritten, source-only diagnostic for the already fitted Q61 detector.

Brackets delimit the entire core clause asserted by the narrator, including
any local negation. An unconfirmed, conditional, proposed or questioned event
is not an assertion. No brackets in a report means zero assertions in scope.
Gold labels are independent of classifier output and caption rendering.
"""

import hashlib
import json
import re
from collections import Counter

CASES = {
    "active": (
        "Before lunch, [Aria sent 6 letters to Priya].",
        "[Hugo did not sell 2 maps to Kai] after all.",
        "Despite the delay, [Iris gave Nora 7 books].",
        "In fact [Milo did not lend 4 keys to Omar].",
        "[Ravi mailed 3 cards to Tess] on Monday.",
        "Just before closing, [Zane showed June 11 posters].",
        "[Cleo did not give David 5 photos].",
        "As agreed, [Esme lent 8 coins to Luca].",
    ),
    "passive": (
        "At noon, [3 maps were not sent to Tess by June].",
        "[7 books were lent to Cleo by David] yesterday.",
        "After the sale, [Priya was given 2 cards by Hugo].",
        "[Milo was not shown 4 photos by Iris] at the meeting.",
        "In the end [11 stamps were sold to Esme by Kai].",
        "[Omar was mailed 10 tickets by Nora].",
        "[8 letters were not given to Zane by Aria] this week.",
        "Contrary to the draft, [Ravi was not lent 5 keys by Luca].",
    ),
    "dual": (
        "[Nora sent 2 books to Iris], yet [Iris did not send 2 books to Nora].",
        "By noon [Hugo had lent 3 maps to Tess] and [Cleo had sold 7 tickets to Priya].",
        "[8 cards were mailed to June by Ravi], then [June showed 8 cards to Tess].",
        "[Aria gave 3 photos to Kai]. Later [Kai gave Aria 4 letters].",
        "[David did not lend 9 coins to Luca] but [Luca did lend 7 coins to David].",
        "Once [Esme sold 5 posters to Milo], [Milo sent 3 posters to Zane].",
        "[Tess was shown 2 stamps by Omar], whereas [Nora was given 8 stamps by Omar].",
        "[Iris did not sell 6 keys to Priya]. [Priya did not sell 6 keys to Iris] either.",
    ),
    "conditional": (
        "If Aria sold 7 tickets to Hugo, the total would change.",
        "The numbers would balance if Tess lent 2 maps to Cleo.",
        "If 4 photos were shown to June by Iris, would she remember?",
        "Unless Nora sent 3 letters to Kai, we should wait.",
        "If Ravi did not give 8 books to Luca, we need a new plan.",
        "Suppose David mailed 11 cards to Zane. How much would it cost?",
        "Imagine that Esme was given 5 stamps by Priya.",
        "Had Milo sold 6 posters to Omar, the shelf would be empty.",
    ),
    "proposal": (
        "The committee proposed that Tess give 5 books to Aria.",
        "A draft plan calls for Cleo to send 4 maps to Nora.",
        "I suggest that Hugo not lend 3 keys to Priya.",
        "The idea was for 6 photos to be shown to Iris by Milo.",
        "Ravi intends to mail 10 letters to June tomorrow.",
        "The proposal would have Luca sell 7 posters to Zane.",
        "David asked Esme to send 2 tickets to Omar.",
        "A motion to give 8 cards to Kai was withdrawn.",
    ),
    "rumor": (
        "It is only a rumor that Nora gave 4 coins to Priya.",
        "The claim that Aria did not mail 7 letters to Ravi remains unverified.",
        "Someone alleged that Kai sold Tess 8 tickets. No one has checked.",
        "I cannot confirm that 3 photos were shown to Esme by Omar.",
        "An unverified tip says that Cleo lent 5 keys to June.",
        "It is unclear whether 6 books were sent to Milo by Zane.",
        "We have no evidence that Hugo gave 9 stamps to David.",
        "Nobody knows whether Luca did not send 2 cards to Iris.",
    ),
    "question": (
        "Did Priya send 3 photos to Aria?",
        "Were 7 coins lent to Nora by Milo?",
        "Is it true that David did not mail 5 tickets to June?",
        "Can anyone confirm that Ravi showed 4 maps to Tess?",
        "Did Kai give Cleo 8 books or just discuss it?",
        "Was Zane sold 6 posters by Esme?",
        "Do we know whether 2 cards were given to Luca by Hugo?",
        "Has anyone checked whether Iris sent 10 letters to Omar?",
    ),
    "mixed": (
        "If Kai lent 3 maps to Aria, we need a receipt. [Aria gave 2 books to Kai].",
        "The rumor that Milo sold 4 posters to Esme is unconfirmed. [Milo gave 7 cards to Esme].",
        "Did June send 9 photos to Omar? [June did not send 9 photos to Omar].",
        "[Hugo lent Tess 6 keys], despite a proposal to sell them.",
        "We proposed that David mail 2 tickets to Iris. Instead [David mailed 8 letters to Iris].",
        "[5 books were given to Zane by Cleo], though I cannot confirm that Zane gave 3 books to Cleo.",
        "I wonder whether Ravi sold 2 coins to Luca. [Luca did not sell 2 coins to Ravi].",
        "[Nora showed 11 stamps to Priya]. Did Priya show 4 stamps to Nora?",
    ),
}


def panel():
    rows = []
    for family, cases in CASES.items():
        for i, marked in enumerate(cases):
            text, offsets, cursor = "", [], 0
            for match in re.finditer(r"\[([^\[\]]+)\]", marked):
                text += marked[cursor : match.start()]
                start = len(text)
                text += match[1]
                offsets.append([start, len(text)])
                cursor = match.end()
            text += marked[cursor:]
            if "[" in text or "]" in text:
                raise ValueError("unbalanced annotation")
            rows.append(
                {
                    "id": f"{family}-{i + 1:02d}",
                    "family": family,
                    "text": text,
                    "spans": offsets,
                }
            )
    return rows


def digest(rows):
    return hashlib.sha256(
        json.dumps(rows, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


PANEL_SHA256 = "77b65a526ce3cbcd6737eff909d4c5b56fb27321bfde9ba00c5c2cecd7e5dca0"


def _counts(row, predicted):
    """Only exact character spans receive credit. Never align to a near match."""
    expected = row["spans"]
    denied = [s for s in expected if "not" in row["text"][s[0] : s[1]].split()]
    hits = sum(s in predicted for s in expected)
    return Counter(
        reports=1,
        gold=len(expected),
        predicted=len(predicted),
        hits=hits,
        missed=len(expected) - hits,
        extra=len(predicted) - hits,
        exact=int(predicted == expected),
        zero_gold=int(not expected),
        false_positive_reports=int(not expected and bool(predicted)),
        denied=len(denied),
        denied_hits=sum(s in predicted for s in denied),
    )


def report():
    import q61_boundary as detector

    rows = panel()
    if digest(rows) != PANEL_SHA256:
        raise ValueError("challenge panel changed")
    model = detector.fit()
    training = {text for text, _ in detector._samples()}
    by_family = {family: Counter() for family in CASES}
    total, predictions = Counter(), {}
    for r in rows:
        predicted = [list(pair) for pair in detector.spans(model, r["text"])]
        predictions[r["id"]] = predicted
        counts = _counts(r, predicted)
        by_family[r["family"]].update(counts)
        total.update(counts)
    return {
        "panel_sha256": PANEL_SHA256,
        "reference_text_overlap": sum(r["text"] in training for r in rows),
        "weights_sha256": detector.receipt(model)["weights_sha256"],
        "all": dict(total),
        "families": {k: dict(v) for k, v in by_family.items()},
        "predictions": predictions,
    }
