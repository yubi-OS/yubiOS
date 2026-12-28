"""Load the source checkpoints and replay the original public evaluations."""

from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np
import q62_context as context
import q62_identity as local
import q63_identity as links
import q64_ledger as ledger
import q64_panel as prior
import q64b_bind as binder
import q64b_panel as panel
import q64b_stress as stress
from q53_data import HERE, load, save, sha
from q55_freeze import digest

D = prior.ROOT.parent


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def read_context(dest):
    with np.load(dest / "q62-context.npz", allow_pickle=False) as f:
        return {
            n: {
                "vocab": {k: i for i, k in enumerate(f[f"vocab{n}"].tolist())},
                "states": [tuple(s) for s in f[f"states{n}"].tolist()],
                "weights": f[f"weights{n}"],
                "examples": int(f[f"examples{n}"]),
            }
            for n in (1, 2)
        }


def read_identity(file, labels):
    model = load(file)
    check(tuple(model["labels"]) == labels, "identity classes")
    w = np.asarray(model["weights"], dtype="<f8")
    check(
        w.shape == (len(model["columns"]), len(labels)) and np.isfinite(w).all(),
        "bad weights",
    )
    if "rows" in model:
        check(
            (model["ridge"], model["margin"]) == (links.RIDGE, links.MARGIN),
            "identity version",
        )
        return model["columns"], w, model["rows"]
    return model["columns"], w


def test_source_decisions():
    dest = D / "weights/archive/source"
    ctx = read_context(dest)
    common = load(D / "q62/audit.json")
    check(context.receipt(ctx) == common["context"], "scope coefficient receipt")
    cuts = load(D / "q62/cuts.json")
    check(sha(D / "q62/cuts.json") == common["files"]["cuts"], "cuts digest")
    rows = load(D / "q62/reports.json")
    check(len(rows) == len(cuts), "scope row count")
    for row in rows:
        t = row["text"]
        check(context.infer(ctx, t) == cuts[digest(t)]["joint"], "Q62 cuts")
    loc = read_identity(dest / "q62b-identity.json", local.LABELS)
    link = read_identity(dest / "q63-identity.json", links.LABELS)
    bind = load(dest / "q64b-bind.json")
    check(bind == binder.fit(), "Q64b binding coefficients drift")
    for m, ref in [(loc, local.relation_model()), (link, links._fit())]:
        check(
            m[0] == ref[0] and np.array_equal(m[1], ref[1]) and m[2:] == ref[2:],
            "identity coefficients drift",
        )

    # Substitute only the serialized model values. Keep all feature extractors,
    # evaluation functions, inputs, and reference outputs unchanged.
    with ExitStack() as stack, TemporaryDirectory() as tmp:
        for module, name, value in (
            (context, "fit", ctx),
            (local, "fit", ctx),
            (local, "relation_model", loc),
            (links, "_fit", link),
            (ledger, "_context", ctx),
            (binder, "fit", bind),
        ):
            stack.enter_context(patch.object(module, name, return_value=value))
        aggregate = local.evaluate()
        check(aggregate == load(D / "q62/identity.json"), "Q62b identity tallies")
        for name, path in [
            ("development", "q62_links.json"),
            ("identity", "q63_links.json"),
        ]:
            report = links.evaluate(HERE / path)
            check(report == load(D / "q63" / (name + ".json")), "Q63 identity outputs")
        counts = ledger._identity_scores()
        check(counts == load(D / "q64/ledger.json")["identity"], "Q64 identity tallies")
        prior_models = prior.models()
        cuts = {r["id"]: prior.spans(r["text"], prior_models) for r in prior.generate()}
        save(Path(tmp) / "cuts.json", cuts)
        check(
            sha(Path(tmp) / "cuts.json") == load(D / "q64/design.json")["cuts"],
            "Q64 source cuts",
        )
        panel.prepare(Path(tmp))
        check(
            sha(Path(tmp) / "design.json") == sha(D / "q64b/design.json"),
            "Q64b source trace digest",
        )
        save(Path(tmp) / "stress.json", stress.run())
        check(
            sha(Path(tmp) / "stress.json") == sha(D / "q64b/stress.json"),
            "Q64b stress results",
        )
