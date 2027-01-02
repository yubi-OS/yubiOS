"""Post-selection Q59 source and vector transport. No model promotion."""

from collections import Counter
from copy import deepcopy

import torch
from q53_data import load, sha
from q55_data import batches
from q55_freeze import digest
from q55b_generate import Generator
from q56v_acquire import verify
from q57_cache import stream
from q59d_fixture import cases, dumps
from q59d_reader import discover, replay, verify_proof
from q59p_measure import PANEL, ROOT
from q59p_source import read
from ssm_codec import pack, unpack

VERDICTS = {"supported", "contradicted", "unknown", "inconsistent"}


def examples():
    found = {}
    for i, (bundle, _) in enumerate(cases()):
        answer = discover(bundle, policy="value", budget=102)
        status = answer["prediction"]
        if status in VERDICTS and status not in found:
            if not replay(bundle, answer) or not verify_proof(bundle, answer):
                raise ValueError("reference proof failed")
            found[status] = (i, bundle, answer)
            if set(found) == VERDICTS:
                return found
    raise ValueError("missing verdict")


def inventory():
    texts = set()
    evidence = {}
    for status, (i, _, answer) in examples().items():
        texts.add(answer["query"])
        texts.update(c["text"] for c in answer["citations"])
        evidence[status] = {
            "fixture_index": i,
            "receipt_sha256": digest(dumps(answer)),
            "proof_slots": len(answer["proof"]),
            "citation_slots": len(answer["citations"]),
        }
    ordered = sorted(texts, key=digest)
    return ordered, {
        "cases": evidence,
        "strings": len(ordered),
        "digest": digest("\n".join(ordered)),
    }


def prepare(folder):
    ordered, lock = inventory()
    batches(folder, "citation", ordered)
    return lock


def recover(text, vector):
    recovered, row = unpack(pack(text, vector))
    if text != recovered or vector.tobytes() != row.tobytes():
        raise ValueError("lossless transport failed")
    return recovered, row


def prose_transport(bank, model):
    panel = ROOT / "panel.json"
    if sha(panel) != PANEL:
        raise ValueError("prose panel drift")
    rows = load(panel)
    if set(bank) != {r["text"] for r in rows}:
        raise ValueError("wrong prose inputs")
    stats = Counter()
    routes = Counter()
    proposed = {}
    for r in rows:
        text = r["text"]
        restored, row = recover(text, bank[text])
        original = model.propose(bank[text])
        reading = read(text)
        if model.propose(row) != original or read(restored) != reading:
            raise ValueError("proposal or source replay failed")
        options = original["options"]
        proposed[r["id"]] = options
        routes[original["route"]] += 1
        stats["roundtrips"] += 1
        stats["source_assertions" if reading else "source_deferrals"] += 1
        stats["candidates"] += len(options)
        stats["original_text_offered"] += any(o["text"] == text for o in options)
        frames = [o["frame"] for o in options if o["frame"] is not None]
        gold = r["gold"]
        if gold is None:
            stats["guards"] += 1
            stats["guards_with_frame"] += bool(frames)
            continue
        stats["targets"] += 1
        stats["targets_with_frame"] += bool(frames)
        stats["gold_offered"] += gold in frames
        stats["roles_offered"] += any(
            all(f[k] == gold[k] for k in ("actor", "recipient")) for f in frames
        )
    return {**stats, "routes": dict(routes), "options_sha256": digest(dumps(proposed))}


def proof_transport(bank):
    ordered, lock = inventory()
    if lock != load(ROOT / "citation-lock.json") or set(bank) != set(ordered):
        raise ValueError("citation drift")
    restored = {text: recover(text, bank[text])[0] for text in ordered}
    stats = Counter(roundtrips=len(restored))
    for _, bundle, answer in examples().values():
        original = deepcopy(bundle)
        original["query"] = restored[answer["query"]]
        for c in answer["citations"]:
            original["records"][c["address"]]["body"]["text"] = restored[c["text"]]
        if not replay(original, answer) or not verify_proof(original, answer):
            raise ValueError("proof replay failed")
        stats["proofs_preserved"] += 1
        bad = dict(original, query=original["query"] + "!")
        if replay(bad, answer) or verify_proof(bad, answer):
            raise ValueError("query mutation accepted")
        stats["query_edits_rejected"] += 1
        for c in answer["citations"]:
            addr = c["address"]
            for op in ("edit", "delete"):
                bad = deepcopy(original)
                record = bad["records"][addr]
                if op == "edit":
                    record["body"]["text"] += "!"
                else:
                    del record["body"]
                if replay(bad, answer) or (
                    addr in answer["proof"] and verify_proof(bad, answer)
                ):
                    raise ValueError("source mutation accepted")
                stats["citation_" + op + "_rejected"] += 1
            if addr in answer["proof"]:
                shorter = dict(answer, proof=[a for a in answer["proof"] if a != addr])
                if verify_proof(original, shorter):
                    raise ValueError("incomplete proof accepted")
                stats["proof_omissions_rejected"] += 1
    return dict(stats)


def measure(folder, weights):
    torch.set_num_threads(1)
    verify(weights)
    prose, p = stream(folder, "prose")
    cited, c = stream(folder, "citation")
    return {
        "streams": {**p, **c},
        "panel_sha256": PANEL,
        "prose": prose_transport(prose, Generator(weights)),
        "citation": proof_transport(cited),
    }
