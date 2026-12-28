"""Q60 transfer scope checks use only the text, never panel IDs, at inference."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from q55_freeze import digest
from q60_panel import ROOT
from q60_verify import (
    controls,
    evaluate,
    judge,
    pairs_for,
    parse_source,
    read,
    replay,
    toggle_background,
)

YES = "The sensor is not active. To Tess, Hugo has mailed 4 stamps since dawn."
NO = YES.replace("has mailed", "has not mailed")
ACTIVE = "Hugo mailed 4 stamps to Tess."
DENIAL = "Hugo did not mail 4 stamps to Tess."
WRONG = "Tess mailed 4 stamps to Hugo."
WRONG_N = "Tess did not mail 4 stamps to Hugo."


class Verify(unittest.TestCase):
    def test_frozen(self):
        rows = list(reversed(json.loads((ROOT / "panel.json").read_text())))
        texts = [r["text"] for r in rows]
        records = list(map(read, texts))
        self.assertEqual([r["frame"] for r in records], [r["gold"] for r in rows])
        c = controls(texts, records, pairs_for(texts, records))
        self.assertEqual(c["background_edit_preserved_frame"], 512)
        self.assertEqual(c["matched_contradiction"], 256)
        self.assertEqual(c["global_not_correct"], 384)
        self.assertEqual(c["global_both_correct"], 128)
        self.assertEqual(c["parity_correct"], 256)
        self.assertEqual(c["missing_deferred"], 512)
        self.assertEqual(c["swap_unknown"], 256)
        self.assertEqual(c["predicate_unknown"], 256)

    def test_spans(self):
        r = read(NO)
        self.assertTrue(r["background_negative"])
        self.assertTrue(r["frame"]["negative"])
        for key in ("context", "negative"):
            a, b = r["spans"][key]
            self.assertEqual(NO[a:b], " not")
        self.assertNotEqual(r["spans"]["context"], r["spans"]["negative"])
        alt = toggle_background(NO, r)
        self.assertEqual(parse_source(alt), parse_source(NO))
        self.assertFalse(read(alt)["background_negative"])
        self.assertFalse(parse_source(YES)["negative"])

    def test_bad_syntax(self):
        for bad in (
            YES + " ",
            NO + NO,
            NO.replace("mailed", "mail"),
            NO.replace("Tess", "Hugo"),
            YES.replace("Tess", "Pat"),
            YES.replace("has", "may have"),
            '"' + NO + '"',
            YES.replace("4", "seventeen"),
            YES.replace("4", "04"),
            YES.replace("since dawn", "before noon"),
            YES.replace("stamps", "boxes"),
            None,
            7,
            {},
        ):
            self.assertIsNone(parse_source(bad))
        self.assertIsNone(
            judge(YES, "Hugo did mail 4 stamps to Tess before noon. The gate was open.")
        )
        with self.assertRaisesRegex(ValueError, "partner"):
            pairs_for([NO], [read(NO)])

    def test_receipt(self):
        r = judge(YES, NO, captions=(ACTIVE, DENIAL))
        self.assertEqual(r["prediction"], "contradicted")
        self.assertTrue(replay(r, YES, NO))
        self.assertFalse(replay(r, YES, YES))
        self.assertFalse(replay(r, NO, YES))
        self.assertFalse(replay(r, YES, toggle_background(NO, read(NO))))
        self.assertFalse(replay(dict(r, prediction="supported"), YES, NO))
        for caps in (
            (WRONG, WRONG_N),
            (ACTIVE, WRONG_N),
            (),
            (ACTIVE, ""),
            [None, None],
            [{}, {}],
        ):
            self.assertIsNone(judge(YES, NO, captions=caps))
        self.assertEqual(judge(NO, YES.replace("4", "8"))["prediction"], "unknown")

    def test_synthetic_menu(self):
        x, y = digest(YES), digest(NO)
        rows = [{"text": s, "gold": parse_source(s)} for s in (NO, YES)]
        with TemporaryDirectory() as tmp:

            def save(k, v):
                (Path(tmp) / (k + ".json")).write_text(json.dumps(v))

            save("panel", rows)
            save("menu", {x: [ACTIVE, WRONG], y: [WRONG_N] * 9 + [DENIAL]})
            choices = {
                x: {"base": WRONG, "extended": ACTIVE},
                y: {"base": WRONG_N, "extended": DENIAL},
            }
            save("selected", choices)
            save(
                "received",
                {
                    s: {"text": WRONG if s == ACTIVE else s}
                    for s in (ACTIVE, DENIAL, WRONG, WRONG_N)
                },
            )
            out = evaluate(tmp)
            self.assertEqual(out["frozen"]["accepted"], 1)
            self.assertEqual(out["expanded"]["accepted"], 2)
            self.assertEqual(
                out["readers"]["base"]["selected"]["unsupported_raw_contradictions"], 1
            )
            self.assertEqual(
                out["readers"]["extended"]["selected"]["verified_contradictions"], 1
            )
            self.assertEqual(
                out["readers"]["extended"]["returned"]["verified_contradictions"], 0
            )
            save("panel", [dict(r, gold=None) for r in rows])
            out["source"]["full_frames"] = 0
            self.assertEqual(evaluate(tmp), out)
            choices[x]["base"] = "Unlisted"
            save("selected", choices)
            with self.assertRaisesRegex(ValueError, "menu"):
                evaluate(tmp)

    def test_named_relative(self):
        a = "The record names Tess as the person to whom four stamps were mailed by Hugo after lunch. The alarm was not loud."
        b = "The record names Hugo as the person who did not mail 4 stamps to Tess after lunch. The alarm was not loud."
        r = judge(a, b, captions=(ACTIVE, DENIAL))
        self.assertEqual(r["prediction"], "contradicted")
        self.assertTrue(replay(r, a, b))
