"""Check public RBF decisions, including panels where the hypothesis failed."""

import json
import re
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

TOOLS = Path("tools/rbf-field")
DATA = Path("papers/data/rbf-field")


def read(name):
    return json.loads((DATA / f"q{name}.json").read_text())


def check_tests(xml):
    cases = ET.parse(xml).findall(".//testcase")
    for case in cases:
        if any(case.find(tag) is not None for tag in ("skipped", "error", "failure")):
            raise ValueError(f"Public check did not pass: {case.attrib}")
    modules = {part for c in cases for part in c.get("classname", "").split(".")}
    studies = """
        47 48 49 50 51 51b 52 53 54 55 55b 56 56v 57 58 58v 59 59d 59m 59p
        60 60d 60v 61 62 62b 63 64 64b 65 65b 65c 65d 65e 66 66b 66c 66d 67 67e
    """.split()
    for q in studies:
        files = {
            p.stem for p in TOOLS.glob(f"test_q{q}*.py")
            if re.match(rf"test_q{q}(_|$)", p.stem)
        }
        if not files or files - modules:
            raise ValueError(f"Missing public tests for Q{q}: {files - modules}")


def check_readers():
    import numpy as np
    from q50_audit import decision

    q49, q50 = read("49/results"), read("50/results")
    assert q49["gates"] == dict(receiver=False, transfer=False, delivery=False, safety=True)
    # Restore the array comparison used by the pre-serialization decision.
    for row in q50["former"].values():
        row["cells"] = np.array(row["cells"])
    gates = decision(q50, read("50/delivery"))
    assert gates == read("50/diagnostics")["gates"]
    assert not gates["allRecognition"] and not gates["transfer"] and gates["safety"]
    for panels, counts in (
        (q49["readers"], dict(main=25, transfer=25, returns=23)),
        (q50, dict(former=33, names=33, arrival=31, passive=31)),
    ):
        for name, count in counts.items():
            assert len(panels[name]) == count, name
            for arm, row in panels[name].items():
                assert row["pairs"] == sum(row["outcomes"].values()), (name, arm)
                assert row["trials"] == 2 * row["pairs"], (name, arm)

    # Both follow-ups cleared the primary panel and failed replication.
    for name in ("51/results", "51b/primary", "51b/replication", "52/primary", "52/replication"):
        report = read(name)
        assert report["passed"] is all(report["gates"].values()), name
        assert report["passed"] is name.endswith("/primary"), name
        recount = read("51/recount") if name == "51/results" else report["recount"]
        assert recount["eligible"] == report["n"] * 6, name
        if name.startswith("51"):
            totals = report["totals"]["primary"]
            assert recount["orientationBaseNewMatched"][:2] == [
                totals[arm]["oriented"] for arm in ("base", "new")
            ], name
        else:
            receipt = read("52/acceptance")[name.split("/")[1]]
            for key in ("oriented", "checks", "verified"):
                counts = [receipt[arm][key] for arm in ("default", "experimental")]
                assert recount[key] == counts, key

    q53 = read("53/results")
    for panel in ("sick", "disjoint", "conj", "cb", "field", "transfer"):
        row = q53["recount"][panel]
        assert np.sum(row["confusion"]) == row["eligible"], panel
        assert np.trace(row["confusion"]) == row["hits"], panel
    assert q53["passed"] is False and q53["gates"]["transfer"]["joint"] is False
    assert read("53/followup-results")["passed"] is False


def check_followups():
    import numpy as np
    from q55b_generate import parse

    rows = read("54/rows")
    scores = read("54/results")["pooled"]["scores"]
    for column, arm in (("base", "adapter"), ("model", "contrast")):
        confusion = np.zeros((3, 3), dtype=int)
        for row in rows:
            confusion[row["y"], row[column]] += 1
        assert confusion.tolist() == scores[arm]["confusion"], arm

    feedback = read("54/feedback")
    audit = read("54/feedback-check")
    assert audit["verified_choices"] == 192 and read("54/ledger")["overlap"] == 0
    for key in ("proposal_sha", "chosen_sha", "hypotheses", "unique", "batches"):
        assert feedback[key] == audit[key], key
    for panel, exact in (("captions", 52), ("authored", 0)):
        assert feedback[panel]["feedback"] == audit[panel]["feedback"], panel
        assert audit[panel]["feedback"]["exact"] == exact, panel

    replica = read("55/replication-results")
    assert read("55/checks")["independent_choices"] == 1152
    rows = read("55/replication-rows")
    assert replica["independent_choices"] == 2 * len(rows) == 672
    for name, group in (("controlled", rows[:256]), ("blind", rows[256:])):
        for arm in ("initial", "revision"):
            exact = sum(parse(r[arm]) == r["gold"] for r in group)
            assert exact == replica[name][arm]["frame"], (name, arm)
    blind = replica["blind"]["revision"]
    assert (blind["frame"], blind["available"], blind["swapped"]) == (59, 75, 14)

    original, validation = read("56/results"), read("56v/results")
    rows = read("56/rows")
    for panel in ("controlled", "development", "fresh"):
        group = [r for r in rows if r["panel"] == panel]
        assert len(group) == original[panel]["n"], panel
        exact = sum(parse(r["q56"]) == r["gold"] for r in group)
        assert exact == original[panel]["q56"]["frame"], panel
    assert all(original["criteria"].values())
    assert {k for k, v in validation["checks"].items() if not v} == {"stable_fields"}
    for row, roles, frames in ((original["fresh"], 89, 85), (validation["primary"], 88, 80)):
        assert row["n"] == 96 and (row["q56"]["roles"], row["q56"]["frame"]) == (roles, frames)

    for wave, delta in (("test", 7), ("replica", 1)):
        result = read(f"57/{wave}-results")
        assert result["n"] == 640 and result["audit"]["permutation_changes"] == 0, wave
        gain = result["arms"]["gain"]
        pair = gain["vs_q56"]
        assert gain["facts"] - result["arms"]["q56"]["facts"] == delta, wave
        assert pair["repairs"] - pair["harms"] == delta, wave

    for name, waves in (("58", ("test", "replica")), ("58v", ("crossed", "matched"))):
        result = read(f"{name}/results")
        assert result["regenerated"]["missing_keys"] == 0, name
        for wave in waves:
            source = result[wave]["identity"]["source"]
            assert result[wave]["facts"]["n"] == 384, wave
            assert source["correct"] == source["n"] == 192, wave
            assert source["false_exclusions"] == 0, wave


def replay_public_panels():
    """Recompute these reports from the released rows and control generators."""
    import q56v_ledger
    import q56v_stats
    import q57_ledger_bench
    import q58_challenge
    import q58v_data
    import q58v_partitions
    import q58v_worlds

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "rows.json").write_bytes((DATA / "q56v/rows.json").read_bytes())
        q56v_stats.report(root)
        assert json.loads((root / "results.json").read_text()) == read("56v/results")
        q58v_data.stage(root)
        assert json.loads((root / "design.json").read_text()) == read("58v/design")

    for name, generate in (
        ("56v/ledger", q56v_ledger.report),
        ("57/ledger", q57_ledger_bench.report),
        ("58/challenge", q58_challenge.report),
        ("58v/worlds", q58v_worlds.score),
        ("58v/partitions", q58v_partitions.report),
    ):
        print(f"Rebuilding Q{name}", flush=True)
        assert json.loads(json.dumps(generate())) == read(name), name


def check_q66_extensions():
    """Verify the development outcomes that prevented promotion."""
    from q66b_score import score

    vector = read("66b/vector-results")
    assert score(DATA / "q66b") == vector
    assert vector["comparisons"]["second"]["q65e_29"]["positive"] is True
    assert vector["qualified_delivery"] == 0
    controlled = read("66b/panel-results")
    assert controlled["controlled_only"] == {
        "bounds": True, "delivery": True, "nonempty": True, "safety": True,
    }
    # A controlled win could not establish a positive delivered F1 gain on
    # either collection. Neither was independently human adjudicated.
    prose = read("66b/prose-results")
    assert prose["pilot_only"] is True
    for group, gold, extras in (("presidents", 22, 0), ("clemens", 11, 1)):
        row = prose["groups"][group]["q66b"]["delivered"]
        assert (row["documents"], row["gold"], row["extras"]) == (20, gold, extras)
        assert row["matched"] == 0 and row["f1"] == 0, group

    # The Q66c pilot lost to ordinary ridge and regressed on explicit empties.
    pilot = read("66c/vector")["stats"]["all"]
    assert (pilot["selective"]["second"], pilot["ordinary"]["second"]) == (412, 416)
    challenge = read("66c/challenge-results")
    old, new = (challenge["totals"][arm] for arm in ("q66b", "q66c"))
    assert (new["reports"], old["exact"], new["exact"]) == (60, 26, 42)
    assert (old["empty_exact"], new["empty_exact"]) == (1, 0)
    assert challenge["changes"]["losses"] == ["empty-a"]

    # Keep the later 72-report trial separate from the 60-report pilot.
    trial = read("66c/trial/source-results")
    fresh = trial["fresh"]["groups"]["all"]
    scope = fresh["scope"]
    assert (scope["documents"], scope["exact"], scope["matched"]) == (72, 63, 93)
    assert scope["empty_targets"] == fresh["q66b"]["empty_exact"] == 4
    assert scope["empty_exact"] == 1
    letters = trial["letters"]["groups"]["all"]["scope"]
    assert (letters["gold"], letters["matched"], letters["extras"]) == (33, 0, 1)


def check_decisions():
    # Replay success does not imply a successful primary or joint result.
    assert read("64/results")["primary_pass"] is False
    q64b = read("64b/results")
    assert q64b["vector_pass"] is True and q64b["source_pass"] is False
    for panel in (
        "65/gates", "65/guarded-gates", "65b/gates", "65c/gates",
        "65c/confirmation/gates", "65c/final/gates", "65d/gates",
        "65d/confirmation/gates", "65d/recovery/gates", "65d/validation/gates",
    ):
        assert read(panel)["joint"] is False, panel
    gates = read("65e/gates")
    assert set(gates) == {"vector", "preservation", "source", "delivery", "warrants", "joint"}
    assert all(v is True for v in gates.values()), gates
    source = read("66/source-results")
    assert source["joint"] is False
    assert source["gates"] == {
        "safety": True, "qualified": True, "external": True,
        "lincoln": False, "austen": False, "q65e_regression_record": True,
    }
    check = read("66/followup")
    assert check["controlled_dev"]["original"]["opposite_sign"] == 11
    assert check["challenge"]["revision"]["exact"] == 96
    assert check["extra"]["revision"]["matched"] == 4
    check_q66_extensions()

    # Reconstruct Q66c from public decisions, including the unsuccessful controls.
    from q66c_ablate import compare
    from q66c_budget import analyze
    from q66c_measure import score
    from q66c_scenarios import TRIAL

    assert score(TRIAL) == read("66c/trial/scores")
    assert compare(TRIAL) == read("66c/trial/ablation-results")
    assert analyze(TRIAL) == read("66c/trial/budget")
    original = read("66c/trial/preservation")["results"]["primary"]
    assert original["inventory_and_count"]["decisions"]["failed"] == 12


    # Q66d public tests rebuild these scores. Keep lost successes visible even
    # when the final totals are equal, and keep direct and delivered separate.
    routed = read("66d/routing")
    refit = read("66d/transfer")
    assert (routed["cost"], refit["cost"]) == (16, 32)
    known = refit["panels"]["known"]
    assert [known["metrics"][k]["full"] for k in ("nine", "selective", "wide", "event", "screened")] == [52, 56, 60, 84, 84]
    assert [known["contrasts"][k]["losses"] for k in ("event_vs_wide", "screened_vs_wide")] == [9, 0]
    assert refit["panels"]["novel"]["metrics"]["wide"]["invented"] == 16
    assert routed["history"]["preservation"]["primary"]["failed"] == 12
    edit = read("66d/residual")["totals"]["all"]["residual1"]
    assert (edit["direct"], edit["returned"]) == (112, 84)
    source = read("66d/span-results")["scores"]
    assert [source[k]["span"]["strict"] for k in ("letters", "lists", "challenge")] == [12, 73, 40]
    assert read("66d/evidence")["matched"]["groups"]["total"]["evidence"]["return_failures"] == 0


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions must be enabled for the public audits")
    sys.path.insert(0, str(TOOLS.resolve()))
    check_tests(sys.argv[1])
    check_readers()
    check_followups()
    check_decisions()
    replay_public_panels()
    print("Verified public decisions, including failed replications and Q65e joint success")
