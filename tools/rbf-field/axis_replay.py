"""Offline Q49 replication replay. Run beside the frozen reports in the checkout."""

import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from axis_audit import audit
from axis_data import OUT, N
from axis_factors import factors
from axis_freeze import freeze
from axis_verify import verify


def replay(archive):
    names = [f"{i}.{ext}" for i in range(N) for ext in ("json", "f32")] + ["maps.npz"]
    with TemporaryDirectory() as tmp, ZipFile(archive) as saved:
        root = Path(tmp)
        for name in names:
            assert saved.getinfo(name).file_size < 5 * 1024 * 1024
            (root / name).write_bytes(saved.read(name))
        assert freeze(root) == json.loads((OUT / "frozen.json").read_text())
        assert (root / "calls.npz").read_bytes() == saved.read("calls.npz")
        verify(root)
        assert factors(root) == json.loads((OUT / "factors.json").read_text())
        for name, data in audit(root).items():
            assert data == json.loads((OUT / (name + ".json")).read_text()), name
        print("All frozen vectors, one-message calls, paired geometries and reports reproduced.")


if __name__ == "__main__":
    replay(Path(sys.argv[1]))
