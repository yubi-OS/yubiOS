"""Offline invariants for the Q67 public-source and generated studies."""

import json
from collections import Counter

import pytest
import q67_prose as q
from q66d_annotations import sample


def test_synthetic_only():
    rows = q.panel()
    assert rows == json.loads((q.ROOT / "synthetic-rows.json").read_text())
    assert q.synthetic_summary() == json.loads((q.ROOT / "synthetic.json").read_text())
    assert len({row["text"] for row in rows}) == len({row["id"] for row in rows}) == 400
    assert Counter(r["collection"] for r in rows) == {"A": 200, "B": 200}
    assert all(row["origin"] == "synthetic" for row in rows)
    with pytest.raises(ValueError, match="document schema"):
        sample(rows)


def test_scope_and_identity():
    for row in q.panel():
        family, events = row["family"], row["events"]
        for event in events:
            word = row["text"][slice(*event["span"])]
            v = event["verb"]
            assert word in {v, q.PAST.get(v), "given", "received", "forwarded"}
        if family == "receipt":
            assert events[0]["verb"] == "receive"
            assert row["text"].startswith(events[0]["recipient"] + " received ")
        if family in {"coordinated", "reciprocal", "conflict"}:
            x, y = events
            assert (x["span"] == y["span"]) == (family == "coordinated")
            assert (x["identity"] == y["identity"]) == (family == "conflict")
            if family == "conflict":
                assert x["negative"] != y["negative"] and x["owner"] != y["owner"]
            if family == "reciprocal":
                assert (x["actor"], x["recipient"]) == (y["recipient"], y["actor"])
        if family == "relative_day":
            assert events[0]["day"] == "unknown"
        if family in {"absence", "missing"}:
            assert not events and row["state"] == family


def test_counterfactual_order():
    by_id = {r["id"]: r for r in q.panel()}
    for key, row in by_id.items():
        if row["family"] == "proposal_first":
            other = by_id[key.replace("first", "last")]
            x, y = row["events"][0], other["events"][0]
            assert x["span"] != y["span"]
            assert all(x[k] == y[k] for k in x.keys() - {"span", "identity"})


def test_scope_is_weaker_than_event_negation():
    seq = [
        "d\t0\t0\tdid\tdo\tVBD\t*\t_\t_\t_",
        "d\t0\t1\tnot\tnot\tRB\t*\tnot\t_\t_",
        "d\t0\t2\ttry\ttry\tVB\t*\t_\ttry\ttry",
        "d\t0\t3\tto\tto\tTO\t*\t_\tto\t_",
        "d\t0\t4\tsend\tsend\tVB\t*\t_\tsend\t_",
        "d\t1\t0\tsent\tsend\tVBD\t*\t***",
    ]
    controls = q.conan("\n".join(seq))["verb_token_controls"]
    assert controls["verbs_sentence"]["fp"] == 2
    assert controls["verbs_scope"]["fp"] == controls["verbs_scope"]["tp"] == 1
    assert controls["q55_verb_lemmas_scope"] == {"tp": 0, "fp": 1, "tn": 1, "fn": 0}
    with pytest.raises(ValueError, match="inconsistent negation columns"):
        q.conan("\n".join(seq + [seq[-1].replace("d\t1", "d\t0")]))


def test_role_support_and_blob_guard(tmp_path):
    source = {"Donor": [["X"]], "Recipient": [["Y"]], "Theme": [["Z"]]}
    record = {
        "instance_id": "i",
        "frame": "Transfer",
        "bool_platinum": True,
        "report_dict": {"role_annotations": {**source, "Donor": []}},
        "source_dict": {"role_annotations": source},
    }
    pair = q._project(record)
    assert q.famus([pair])["all_three_roles"] == {"report": 0, "source": 1}
    with pytest.raises(ValueError, match="repeated"):
        q.famus([pair, pair])
    path = tmp_path / "wrong"
    path.write_text("unregistered input")
    with pytest.raises(ValueError, match="unrecognized"):
        q.audit(path, path)


def test_public_receipts():
    d = json.loads((q.ROOT / "public.json").read_text())
    assert d["conan"]["upstream"] == q.SHERLOCK
    assert d["famus"]["upstream"] == q.FAMUS
    for kind, total in [("verbs", 2118), ("q55_verb_lemmas", 31)]:
        x, y = (
            d["conan"]["verb_token_controls"][f"{kind}_{k}"]
            for k in ("sentence", "scope")
        )
        assert sum(x.values()) == sum(y.values()) == total
        assert x["tp"] == y["tp"] and x["fp"] > y["fp"]
    masks = d["famus"]["role_presence"]
    assert set(masks) == set(q.ROLES)
    for side in ("report", "source"):
        assert d["famus"]["all_three_roles"][side] == sum(
            all(r[side]) for r in masks.values()
        )
    assert masks["Transfer"]["report"][0] and not masks["Transfer"]["source"][0]
    assert not masks["Receiving"]["report"][0] and masks["Receiving"]["source"][0]
