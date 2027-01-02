"""Regenerate the two Q65 menu streams absent from their original vector ZIPs."""

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile

import q65_run
import q65b_replay
import ssm_weights
import torch
from q53_data import sha
from q64_replay import restore
from q65e_undated import ROOT


def prepare(archive, base, scratch):
    scratch.mkdir(parents=True, exist_ok=False)
    torch.set_num_threads(1)
    trial = scratch / "b"
    trial.mkdir()
    zpath = archive / "ssm-q65b-inputs.zip"
    if sha(zpath) != "c24d94b3c76b2965a12cfd3e475fe5ae9a0abad8065595db936f9df682774cc7":
        raise ValueError("unexpected Q65b input kit")
    with ZipFile(zpath) as z:
        (scratch / "vectors").mkdir()
        for name in z.namelist():
            if name.startswith(
                ("vectors/keys", "vectors/source", "vectors/span")
            ) and name.endswith(".f32"):
                with (scratch / "vectors" / Path(name).name).open("xb") as out:
                    out.write(z.read(name))
    q65b_replay.prepare(trial)
    ssm_weights.install(trial / "weights", replay=True)
    for tag in ("source", "span"):
        restore(trial, scratch, tag)
    q65_run.propose(trial, trial / "weights", trial=q65_run.Q65B)
    q65b_replay.check(trial, "lists.json")
    restore(trial, scratch, "keys")
    q65_run.choose(trial, trial / "weights", trial=q65_run.Q65B)
    q65_run.frozen(trial, "choices", trial=q65_run.Q65B)

    # The registered undated runner writes trial manifests next to its tools.
    # Copy the original files so the published dated control stays untouched.
    (scratch / "scratch-only").touch()
    code = scratch / "tools/rbf-field"
    shutil.copytree(
        Path(q65_run.__file__).parent,
        code,
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    shutil.copytree(
        ROOT.parent,
        scratch / "papers/data/rbf-field",
        ignore=shutil.ignore_patterns("recovery-audit", "replay-inputs"),
    )
    subprocess.run(
        [
            sys.executable,
            "-B",
            str(code / "q65e_undated.py"),
            str(base / "primary"),
            str(base / "undated"),
            "--scratch",
            str(scratch),
        ],
        cwd=scratch,
        check=True,
    )
    if json.loads((scratch / "outcome.json").read_bytes()) != json.loads(
        (ROOT / "undated.json").read_bytes()
    ):
        raise ValueError("undated outcome changed")
    print("Q65b choices and Q65e undated outcome verified")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("archive", "base", "scratch"):
        p.add_argument(name, type=Path)
    prepare(*(v.resolve() for v in vars(p.parse_args()).values()))
