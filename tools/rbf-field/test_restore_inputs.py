"""Check the numerical replay inputs independently of prediction and fitting."""

import hashlib
import io
import stat
import zipfile

import pytest
import restore_inputs as kits


def sha(data):
    return hashlib.sha256(data).hexdigest()


def test_full_archive_restore(tmp_path):
    groups = list(kits.kits())
    assert [name for name, *_ in groups] == [
        "primary",
        "undated",
        "original",
        "probe",
        "prior",
        "pilot",
        "trial",
    ]
    assert sum(len(parts) for _, parts, *_ in groups) == 67
    base = tmp_path / "inputs"
    assert kits.restore(base) == 374
    assert sum(p.is_file() for p in base.rglob("*")) == 380
    assert (base / "original/editverbs.f32").read_bytes() == b""
    assert (base / "trial/reports.f32").stat().st_size == 5120 * 4096


@pytest.fixture
def sample(tmp_path, monkeypatch):
    path = tmp_path / "sample.part-00"
    payload = b"[]\n"
    manifest = tmp_path / "numerical.sha256"
    manifest.write_text(f"{sha(payload)}  rows.json\n")
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("rows.json", payload)
    checksum = sha(path.read_bytes())
    groups = [("tiny", {path: checksum}, checksum, manifest)]
    monkeypatch.setattr(kits, "kits", lambda: groups)
    return groups


def test_verify_never_overwrites(sample, tmp_path):
    base = tmp_path / "new"
    with pytest.raises(FileNotFoundError):
        kits.restore(base, check=True)
    assert not base.exists()
    base.mkdir()
    assert kits.restore(base) == kits.restore(base, check=True) == 1
    path = base / "tiny/rows.json"
    path.write_bytes(b"changed")
    with pytest.raises(ValueError, match="restored file mismatch"):
        kits.restore(base)
    assert path.read_bytes() == b"changed"
    path.unlink()
    path.symlink_to(tmp_path / "unrelated")
    with pytest.raises(ValueError, match="linked output"):
        kits.restore(base, check=True)


@pytest.mark.parametrize("damage", ["part", "assembled", "manifest", "member"])
def test_reject_partial_installation(sample, tmp_path, damage):
    _, parts, checksum, manifest = sample[0]
    file = next(iter(parts))
    if damage == "part":
        file.write_bytes(b"corrupt")
    elif damage == "assembled":
        checksum = "0" * 64
    elif damage == "manifest":
        manifest = tmp_path / "mismatch.sha256"
        manifest.write_text("0" * 64 + "  rows.json\n")
    else:
        manifest = tmp_path / "other.sha256"
        manifest.write_text("0" * 64 + "  foreign.json\n")
    sample.append(("broken", parts, checksum, manifest))
    base = tmp_path / "install"
    with pytest.raises(ValueError, match="checksum|archive|manifest"):
        kits.restore(base)
    assert not base.exists()


@pytest.mark.parametrize("name", ["../outside", "/path", "link"])
def test_deny_unsafe_members(tmp_path, name):
    blob = io.BytesIO()
    info = zipfile.ZipInfo(name)
    if name == "link":
        info.external_attr = (stat.S_IFLNK | 0o777) << 16
    with zipfile.ZipFile(blob, "w") as z:
        z.writestr(info, b"data")
    manifest = tmp_path / "manifest"
    manifest.write_text(f"{sha(b'data')}  {name}\n")
    with zipfile.ZipFile(blob) as z, pytest.raises(ValueError, match="unsafe member"):
        kits.unpack(z, tmp_path / "data", manifest, False)


def test_bad_part_inventory(tmp_path, monkeypatch):
    # Test the independent Q66 inventory without copying large archives.
    monkeypatch.setattr(kits, "groups", dict)
    for name in ("REPLAY-PARTS.sha256", "REPLAY-KITS.sha256"):
        (tmp_path / name).write_bytes((kits.DATA / name).read_bytes())
    monkeypatch.setattr(kits, "DATA", tmp_path)
    folder = tmp_path / "replay-inputs"
    folder.mkdir()
    for filename in kits.checksums(tmp_path / "REPLAY-PARTS.sha256"):
        (folder / filename).touch()
    extra = folder / "extra.zip.part-88"
    extra.touch()
    with pytest.raises(ValueError, match="inventory"):
        list(kits.kits())
    extra.unlink()
    next(folder.iterdir()).unlink()
    with pytest.raises(ValueError, match="inventory"):
        list(kits.kits())
