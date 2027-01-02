"""Bind Q67 inputs, fitted heads, scripts and published receipts before replay."""

import hashlib
from pathlib import Path


def test_q67_inventory():
    root = Path(__file__).resolve().parents[2]
    study = root / "papers/data/rbf-field/q67"
    manifest = study / "SHA256SUMS"
    covered = set()
    for line in manifest.read_text().splitlines():
        checksum, name = line.split("  ", 1)
        path = (root / name).resolve()
        assert path.is_relative_to(root)
        assert path not in covered
        assert hashlib.sha256(path.read_bytes()).hexdigest() == checksum, name
        covered.add(path)
    artifacts = {p for p in study.rglob("*") if p.suffix in {".json", ".npz", ".gz"}}
    assert artifacts and artifacts <= covered
    assert {
        root / "papers/data/lean/SSMChoiceTree.lean",
        root / "tools/rbf-field/q67_reader.py",
    } <= covered
