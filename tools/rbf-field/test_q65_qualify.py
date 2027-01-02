"""Source limitations must never turn into unrestricted events or votes."""

import json

import numpy as np
import pytest
import q55b_generate
import q65_caution
import q65_events
import q65_qualify
import ssm
from q53_data import load
from q65_panel import ROOT
from q65_scope_check import audit


@pytest.fixture(scope="module")
def model():
    return q65_caution.fit()


@pytest.mark.parametrize(
    ("sentence", "kind"),
    [
        (
            "The archivist puts the odds at fifty percent that Kai sold David four stamps.",
            "probability",
        ),
        ("By noon Omar did not give 7 cards to Tess.", "qualified"),
        (
            "Cleo, the night clerk, did not sell 6 photos to Priya on Monday.",
            "qualified",
        ),
        (
            "With 60 percent confidence that Iris sent Cleo 2 coins, we closed the record.",
            "probability",
        ),
    ],
)
def test_scoped_mentions_stay_out_of_the_ledger(model, sentence, kind):
    r = q65_events.decode(sentence, model, None, object(), qualified=True)
    assert not r["verified"] and not r["evidence"]["verified"] and not r["events"]
    assert not r["evidence"]["partitions"]
    window = r["scope"][0]["limitation"]
    assert window["kind"] == kind and window["text"] == sentence[:-1]


def test_independent_statement_still_survives(model):
    trace = q65_qualify.infer(
        model,
        "There is a 45 percent chance that Kai sold David four stamps. June sent Omar five books.",
    )
    assert [m["scope"] for m in trace] == ["defer", "asserted"]
    assert trace[1]["frame"]["actor"] == "June"


def test_qualified_cli_skips_feedback(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(q55b_generate, "Generator", lambda _: None)
    report, cache = tmp_path / "report.txt", tmp_path / "cache.json"
    report.write_text("By noon Omar did not give 7 cards to Tess.")
    cache.write_text('["unused"]')
    np.ones(1024, dtype="<f4").tofile(cache.with_suffix(".f32"))
    assert (
        ssm.main(
            [
                "events",
                str(report),
                "--q65-qualified",
                "--weights",
                str(tmp_path),
                "--cache",
                str(cache),
            ]
        )
        == 0
    )
    r = json.loads(capsys.readouterr().out)
    assert not r["events"] and r["scope"][0]["limitation"]["kind"] == "qualified"


def test_scope_audit():
    result = audit()
    assert result == load(ROOT / "scope-check.json")
    for kind in ("asserted", "probability", "qualified"):
        assert result["scope_only"][kind] == {kind: 8}
    assert result["retrospective"]["followup"]["empty"]["alarms"] == 0
