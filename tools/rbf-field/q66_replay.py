"""Offline reproduction with public data. No external model or raw vectors."""

import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from q53_data import load, save, sha
from q66_evaluate import ROOT, predict, records, score
from q66_followup import run
from q66_switch_audit import audit


def replay():
    for line in (ROOT / "design.sha256").read_text().splitlines():
        expected, name = line.split()
        if sha(ROOT / name) != expected:
            raise ValueError("design drift " + name)
    for f, h in load(ROOT / "receipts.json")["code"].items():
        if sha(Path(__file__).with_name(f)) != h:
            raise ValueError("vector code drift " + f)
    if load(ROOT / "switch-audit.json") != audit(ROOT):
        raise ValueError("independent vector audit disagrees")
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        save(work / "records.json", [r["text"] for r in records()])
        shutil.copyfile(ROOT / "overlap.json", work / "overlap.json")
        predict(work)
        gates = score(work)
        run(work)
        for output in (
            "readback",
            "source-picks",
            "source-results",
            "followup",
            "followup-picks",
        ):
            name = output + ".json"
            if load(work / name) != load(ROOT / name):
                raise ValueError("public replay drift " + name)
    return gates


if __name__ == "__main__":
    print("Replayed source decisions and audited sealed choices", replay())
