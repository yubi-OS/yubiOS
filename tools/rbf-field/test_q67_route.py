"""Recount the routing diagnostic separately from frozen comparison totals."""

import gzip
import json
from collections import Counter

from q67_prose import panel
from q67_replay import OUT, Generator, commit, frame
from q67_route import synthetic_safety
from q67_trace import ARCHIVE, ROOT


def test_controls_are_offers_only():
    item = json.loads(gzip.decompress((OUT / "route.json.gz").read_bytes()))
    actual = synthetic_safety(Generator(ROOT / "weights"))
    assert item["synthetic"] == actual
    assert actual["counts"] == {"rows": 140, "event": 100, "extra_proposals": 0}
    assert [x["id"] for x in actual["details"]] == [
        x["id"] for x in panel() if x["state"] != "asserted"
    ]
    assert item["nonassertions"] == {"rows": 176, "event": 176, "extra_proposals": 0}


def test_unrouted_retries_include_every_failure():
    item = json.loads(gzip.decompress((OUT / "route.json.gz").read_bytes()))
    for tag, panel_file, n, delivered in [
        ("paired", ARCHIVE / "paired/panel.json", 15, 6),
        ("live-1", OUT / "challenge.json", 2, 0),
    ]:
        cases = json.loads(panel_file.read_bytes())
        saved = json.loads(gzip.decompress((OUT / (tag + ".json.gz")).read_bytes()))
        retry = item[tag]
        assert {int(i) for i in retry["decisions"]} == {
            i for i, r in enumerate(saved["records"]) if not r.get("menu")
        }
        c = Counter()
        for i, d in retry["decisions"].items():
            target = cases[int(i)]["fact"]
            chosen = d["choice"]
            assert chosen == commit(d["menu"], chosen["index"]).record()
            ack = retry["returns"][chosen["caption"]]
            returned = ack["committed"]
            assert returned == commit(ack["menu"], returned["index"]).record()
            c.update(
                retries=1,
                slots=len(d["menu"]),
                offered=int(target in list(map(frame, d["menu"]))),
                selected=int(target == chosen["fields"]),
                faithful=int(target == chosen["fields"] == returned["fields"]),
            )
        assert (
            c
            == retry["counts"]
            == {
                "retries": n,
                "slots": 29 * n,
                "offered": n,
                "selected": delivered,
                "faithful": delivered,
            }
        )


def test_first_point_of_loss():
    import q67_audit

    reports = q67_audit.run()
    assert reports == json.loads((OUT / "attribution.json").read_bytes())
    assert reports["paired"]["stage"]["policy_q65e"] == {
        "sender": 51,
        "ranking": 65,
        "unrouted": 15,
        "faithful": 253,
    }
    assert reports["live-1"] == reports["live-2"]
