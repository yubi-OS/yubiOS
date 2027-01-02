"""OMN-269/270. Negative controls for replay inputs and nested test ownership."""

import importlib.util
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest
import replay_assets

GUARD = Path(__file__).resolve().parents[3] / ".github/lean/check_rbf_tests.py"
spec = importlib.util.spec_from_file_location("guard", GUARD)
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)


@pytest.fixture
def reports(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for stem in (
        "test_main",
        "test-q46",
        "test-passive",
        *guard.STANDALONE,
        "tests/test_main",
        "tests/test_nested",
    ):
        path = guard.TOOLS / f"{stem}.py"
        path.parent.mkdir(exist_ok=True, parents=True)
        path.touch()
    for folder in (".github/lean", ".github/workflows"):
        Path(folder).mkdir(parents=True)
    Path(".github/lean/rbf-research.sh").touch()
    for job in ("lean-check", "lean-run"):
        Path(f".github/workflows/{job}.yml").write_text(
            "run: bash .github/lean/rbf-research.sh\nrun: bash .github/lean/rbf-later.sh\n"
        )
    for name, items in [
        ("main", ["test_main.test_it"]),
        ("early", guard.REQUIRED_Q46),
        ("nested", ["tests.test_main.Case.test_x", "tests.test_nested.test_x"]),
    ]:
        root = ET.Element("testsuite")
        for item in items:
            cls, case = item.rsplit(".", 1)
            ET.SubElement(
                root, "testcase", classname="tools.rbf-field." + cls, name=case
            )
        ET.ElementTree(root).write(name)
    return "main", "early", "nested"


def test_distinct_paths_and_missing_report(reports):
    guard.inventory(*reports)
    Path("nested").unlink()
    with pytest.raises(FileNotFoundError):
        guard.inventory(*reports)


@pytest.mark.parametrize(
    "fault", ["omit", "empty", "skip", "owner", "duplicate", "q46"]
)
def test_bad_inventory_fails(reports, fault):
    path = {"owner": "early", "q46": "early"}.get(fault, "nested")
    tree = ET.parse(path)
    root = tree.getroot()
    if fault in ("omit", "q46"):
        root.remove(root[-1])
    elif fault == "empty":
        root.clear()
    elif fault == "skip":
        ET.SubElement(root[0], "skipped")
    elif fault == "owner":
        ET.SubElement(root, "testcase", classname="test_main", name="test_other")
    elif fault == "duplicate":
        root.append(root[0])
    tree.write(path)
    with pytest.raises(ValueError):
        guard.inventory(*reports)


def test_historical_inputs_are_local_and_checked(tmp_path):
    key = "width/bge-m3-bank.zip"
    replay_assets.restore(tmp_path, only=[key])
    replay_assets.restore(tmp_path, only=[key], check=True)
    (tmp_path / key).write_bytes(b"damaged")
    with pytest.raises(ValueError, match="digest mismatch"):
        replay_assets.restore(tmp_path, only=[key])
    (tmp_path / key).unlink()
    with pytest.raises(FileNotFoundError):
        replay_assets.restore(tmp_path, only=[key], check=True)
