"""Offline checks for the split SSM asset manifest and loader."""

import hashlib
import json
from io import BytesIO

import pytest
import replay_split as assets


@pytest.fixture
def kit(monkeypatch):
    rows = {}
    files = {}
    for target in ("q65e/inputs/example.zip", "weights/example.npz"):
        name = assets.BANK / target
        parts = {}
        full = hashlib.sha256()
        for i in range(2):
            key = f"{name.as_posix()}.part-{i:02d}"
            data = key.encode("utf-8")
            files[key] = data
            parts[key] = hashlib.sha256(data).hexdigest()
            full.update(data)
        rows[name] = (full.hexdigest(), parts)
    calls = []

    def download(url, timeout):
        assert url.startswith(assets.URL)
        key = url.removeprefix(assets.URL)
        calls.append(key)
        return BytesIO(files[key])

    monkeypatch.setattr(assets, "urlopen", download)
    monkeypatch.setattr(assets, "groups", lambda: rows)
    return files, calls, rows


def test_snapshot_covers_all_parts():
    rows = assets.groups()
    assert [len(parts) for _, parts in rows.values()] == [9, 8, 2, 2]
    # Uses only the published manifests. Standalone verification works offline.
    for digest, _ in rows.values():
        assert len(bytes.fromhex(digest)) == 32
    audit = json.loads((assets.ROOT / assets.BANK / "review-payload.json").read_bytes())
    assert assets.REV == audit["head"]
    expected = {
        row["path"]: row["sha256"]
        for row in audit["inventory"]
        if row["group"] == "split"
    }
    assert {
        key: h for _, parts in rows.values() for key, h in parts.items()
    } == expected


def test_hydrate_resume_and_copy_offline(tmp_path, kit):
    files, calls, _ = kit
    assert assets.restore(tmp_path, weights_only=True) == 2
    assert all("/weights/" in name for name in calls)
    assert assets.restore(tmp_path) == 2
    assert assets.restore(tmp_path) == 0
    assert assets.restore(tmp_path, check=True) == 0
    assert assets.restore(tmp_path / "copy", source=tmp_path) == 4
    assert sorted(calls) == sorted(files)
    for key, data in files.items():
        assert (tmp_path / "copy" / key).read_bytes() == data


def test_missing_and_corrupt_cache_do_not_fetch(tmp_path, kit):
    files, calls, _ = kit
    with pytest.raises(FileNotFoundError):
        assets.restore(tmp_path, check=True)
    with pytest.raises(FileNotFoundError):
        assets.restore(tmp_path, source=tmp_path / "missing")
    bad = tmp_path / next(iter(files))
    bad.parent.mkdir(parents=True)
    bad.write_bytes(b"bad")
    with pytest.raises(ValueError, match="Part size or checksum"):
        assets.restore(tmp_path)
    assert bad.read_bytes() == b"bad"
    assert not calls


def test_bad_fetch_leaves_no_partial_file(tmp_path, kit):
    files, _, _ = kit
    key = next(iter(files))
    files[key] = b"truncated"
    with pytest.raises(ValueError, match="Part size or checksum"):
        assets.restore(tmp_path)
    assert not (tmp_path / key).exists()


def test_reject_reordered_parts(tmp_path, kit):
    _, _, rows = kit
    target = next(iter(rows))
    digest, parts = rows[target]
    rows[target] = digest, dict(reversed(parts.items()))
    with pytest.raises(ValueError, match="Assembled checksum"):
        assets.restore(tmp_path)


def test_refuse_unlisted_fragments_and_symlinks(tmp_path, kit):
    files, calls, _ = kit
    name = tmp_path / next(iter(files))
    name.parent.mkdir(parents=True)
    extra = name.with_suffix(".part-99")
    extra.touch()
    with pytest.raises(ValueError, match="Unexpected part"):
        assets.restore(tmp_path)
    extra.unlink()
    name.symlink_to(tmp_path / "other")
    with pytest.raises(ValueError, match="Unexpected part"):
        assets.restore(tmp_path)
    assert not calls


def test_manifest_rejects_duplicate_keys(tmp_path):
    file = tmp_path / "parts"
    file.write_text(("f" * 64 + "  same.part-00\n") * 2)
    with pytest.raises(ValueError, match="Invalid checksum entry"):
        assets.checksums(file)
