"""Fit on the archived bank, then compare independent numeric export with in-fit decoding."""
import argparse
import importlib.util
import json
from pathlib import Path

import numpy as np

from decoder import decode, experiment, export_profile

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("q9", HERE/"q9-profile.py")
q9 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(q9)


def verify(bank, output, report, checkpoint, training):
    source_rows = json.loads((bank/"rows.json").read_bytes())
    archived = json.loads((report.parent/"width/width-ambient.json").read_bytes())
    previous = {r["term"]: r["text"] for r in archived}
    term = "MedicalEvidenceLevel"
    vector = q9.source_vector(report, bank, term)
    profile = export_profile(checkpoint, vector)
    expected = next(r for r in training if r["term"] == term)
    restored = decode(checkpoint, profile, profile=True)["direct"]
    if restored != expected["compressed"]:
        raise ValueError("independent profile replay differs from the in-fit compressed prediction")
    (output/"ambient-profile.json").write_text(json.dumps(profile,indent=2)+"\n")
    result = dict(term=term, references=sum(r["split"]=="reference" for r in source_rows),
                  field=sum(r["split"]=="field" for r in source_rows), input_width=1024, coordinates="ambient",
                  token_budget=256, seed=34210, numeric_readings=len(profile["readings"]),
                  checkpoint_sha256=profile["checkpoint_sha256"], compressed_in_fit=expected["compressed"],
                  compressed_export_replay=restored, match=True,
                  direct_first_32_matching_archived_Q13=sum(r["direct"]==previous[r["term"]] for r in training))
    (output/"ambient-profile-replay.json").write_text(json.dumps(result,indent=2)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("bank", type=Path)
    p.add_argument("output", type=Path)
    args=p.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    report=HERE.parents[1]/"papers/data/rbf-field/live-schema-readout.json"
    # Validate the exact source bank before fitting.
    q9.source_vector(report,args.bank,"MedicalEvidenceLevel")
    ck=args.output/"q14-profile-ambient.pt"
    rows=json.loads((args.bank/"rows.json").read_bytes())
    x=np.fromfile(args.bank/"vectors.f32",dtype="<f4").reshape(len(rows),1024)
    training=experiment(x,rows,ck,coordinates="ambient",token_limit=256)
    (args.output/"ambient-training-sample.json").write_text(json.dumps(training,indent=2)+"\n")
    verify(args.bank,args.output,report,ck,training)
