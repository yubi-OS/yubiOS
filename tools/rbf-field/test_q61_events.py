"""Exercise the Q61 source command with synthetic local Q55b and Q56 weights."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np
import ssm
from q55_frames import PEOPLE, VALUES
from q55b_generate import Generator
from q56_select import Selector
from q61_boundary import fit
from q61_events import decode_events
from q61_sources import carrier

FIRST = "Aria sent 2 maps to Hugo"
SECOND = "Aria did not send 2 maps to Hugo"
TEXT = f"📚\r\n{FIRST}; then {SECOND}."


class EventCommand(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = fit()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.report = self.root / "report.txt"
        self.report.write_bytes(TEXT.encode())
        self.cache = self.root / "keys.json"
        self.args = ["events", str(self.report), "--weights", str(self.root)]
        # Nonzero second coordinate selects a different polarity in the generator.
        offset = np.hstack(
            [np.eye(1, len(v), int(i == 1)).ravel() for i, v in enumerate(VALUES)]
        )
        weights = np.zeros((1024, len(offset)))
        weights[1, -4:-2] = (-1, 1)
        np.savez(
            self.root / "event.npz",
            event_mean=np.zeros(1024),
            event_weights=weights,
            event_offset=offset,
            route_mean=np.zeros(1024),
            route_weights=np.zeros((1024, 3)),
            route_offset=np.array([1.0, 0, 0]),
        )
        np.savez(
            self.root / "roles.npz",
            mean=np.zeros(1024),
            weights=weights,
            offset=offset,
            centers=np.zeros((16, 1024)),
            axes=np.zeros((16, 1024)),
            bias=-np.arange(16),
        )
        np.savez(
            self.root / "direction.npz",
            people=np.array(PEOPLE),
            mean=np.zeros(1024),
            voice=np.zeros(1024),
            offset=np.array(0.0),
            axes=np.zeros((2, 1024, 16)),
        )
        self.reader = Generator(self.root)
        self.selector = Selector(self.root)
        x, y, other = np.eye(3, 1024, dtype="<f4")
        self.bank = {carrier(s, 0, len(s)): v for s, v in ((FIRST, x), (SECOND, y))}
        self.options = [
            [o["text"] for o in self.reader.propose(v)["options"]] for v in (x, y)
        ]
        self.bank.update({s: other for menu in self.options for s in menu})
        self.bank[FIRST + "."] = x
        self.bank[SECOND + "."] = y
        self.cache.write_text(json.dumps(list(self.bank)))
        np.stack(list(self.bank.values())).tofile(self.cache.with_suffix(".f32"))

    def command(self, *args, expected=0):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = ssm.main([*self.args, *args])
        self.assertEqual(code, expected, err.getvalue())
        return json.loads(out.getvalue()) if out.getvalue() else None

    def test_two_menus_literal_offsets_and_independent_choices(self):
        with patch("ssm_text.cloudflare") as live:
            result = self.command("--q61", "--cache", str(self.cache))
            live.assert_not_called()
        self.assertIs(result["verified"], False)
        self.assertEqual([e["options"] for e in result["events"]], self.options)
        for i, (s, e) in enumerate(zip((FIRST, SECOND), result["events"], strict=True)):
            a, b = e["span"]
            self.assertEqual(e["text"], TEXT[a:b])
            self.assertEqual(e["text"], s)
            self.assertEqual(e["options"][e["index"]], s + ".")
            self.assertEqual(e["frame"]["negative"], bool(i))
            self.assertIs(e["verified"], False)

    def test_explicit_cloudflare_only_needs_spans_and_feedback(self):
        with patch(
            "ssm_text.cloudflare",
            side_effect=lambda strings: [self.bank[s] for s in strings],
        ) as live:
            self.assertEqual(len(self.command("--q61", "--cloudflare")["events"]), 2)
            self.assertEqual(
                set(self.bank), {s for c in live.call_args_list for s in c.args[0]}
            )
            self.assertNotIn(TEXT, self.bank)

    def test_alternate_boundary_fit_is_opt_in(self):
        modified = "Aria recently sent 2 maps to Hugo"
        self.report.write_text(modified + ".")
        self.assertEqual(
            self.command("--q61", "--cache", str(self.cache))["events"], []
        )
        self.bank[carrier(modified, 0, len(modified))] = self.bank[FIRST + "."]
        self.cache.write_text(json.dumps(list(self.bank)))
        np.stack(list(self.bank.values())).tofile(self.cache.with_suffix(".f32"))
        detected = self.command("--cache", str(self.cache), "--modifiers")["events"]
        self.assertEqual([x["text"] for x in detected], [modified])
        self.assertFalse(detected[0]["verified"])

    def test_non_event_keeps_offset_without_caption_feedback(self):
        gen, bank = Mock(), Mock()
        gen.propose.return_value = {"route": "prose", "options": []}
        key = carrier(FIRST, 0, len(FIRST))
        bank.get.return_value = {key: self.bank[key]}
        result = decode_events(FIRST, self.model, gen, bank, self.selector)
        bank.get.assert_called_once_with([key])
        self.assertEqual(
            result["events"],
            [
                {
                    "span": [0, len(FIRST)],
                    "text": FIRST,
                    "options": [],
                    "index": None,
                    "frame": None,
                    "verified": False,
                }
            ],
        )

    def test_no_event_no_calls_and_invalid_reports(self):
        bank = Mock()
        self.assertEqual(
            decode_events("No records.", self.model, self.reader, bank, self.selector),
            {"verified": False, "events": []},
        )
        for bad in ("\t ", None, "x" * 4097):
            with self.assertRaises(ValueError):
                decode_events(bad, self.model, self.reader, bank, self.selector)
        bank.get.assert_not_called()

    def test_no_silent_fallback(self):
        for flags in ([], ["--cloudflare", "--cache", str(self.cache)]):
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                ssm.main([*self.args, "--q61", *flags])
        with patch("ssm_text.cloudflare") as live:
            (self.root / "direction.npz").unlink()
            self.command("--q61", "--cache", str(self.cache), expected=2)
            live.assert_not_called()
