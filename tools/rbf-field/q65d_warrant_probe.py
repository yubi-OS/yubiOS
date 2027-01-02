"""Retrospective source-only warrant binding. No menu access or qualification."""

import argparse
import json
import re
from pathlib import Path

import q65d_recovery as prior
from q53_data import load, save, sha
from q55b_generate import parse
from q64b_panel import accepted
from q65d_evidence_test import TRIPLE, _split
from q65d_panel import ROOT

PANELS = ("primary", "confirmation", "recovery", "validation")
# Restrict the analysis to a single attributed clause followed by one warrant.
# Extract the grammatical speaker separately from the indirect object.
_ROLE = r"[a-z]+(?: [a-z]+){0,2}"
_NP = rf"(?:the|a|an|our|my) {_ROLE}"
_INTRO = re.compile(
    rf"(?:(?:at|during|in|on) {_NP},? )?"
    rf"(?:the|a|an|our|my) (?P<speaker>{_ROLE}) "
    r"(?:said|says|reported|testified|asserted|claimed|alleged|stated|recalled|wrote|insisted|"
    rf"told (?P<listener>{_NP}|us|me))"
    rf"(?: (?:at|in|to|on) {_NP})?(?: that|,?)"
)
_CLAIM = (
    rf"(?:(?:the|this|that) )?(?:(?P<owner>{_ROLE})'s )?"
    r"(?:testimony|statement|account|claim|assertion|allegation|story|report|recollection)"
)
_CONTENT = re.compile(rf"(?:the (?:truth|accuracy) of {_CLAIM})")
_TRUTH = re.compile(
    r"(?:that )?(.+?) (?:is|was|to be) (?:true|accurate|correct|truthful)"
)
_METHOD = re.compile(rf" by {prior._CHECK} {prior._RESOURCE}$")
_CONFLICT = re.compile(
    r"\b(?:and|or|nor|but|if|unless|whether|no|not|neither|other|another|different|former|latter|second|only|said|told|heard|denied|denies|claims?)\b"
)


def _bound(prefix, follow):
    src = _INTRO.fullmatch(prefix)
    authority = prior._AUTHORITY.match(follow)
    if not src or not authority or prior.frozen.DOUBT.search(follow):
        return False
    speaker = src["speaker"]
    if (
        _CONFLICT.search(speaker)
        or prior.frozen.DOUBT.search(prefix)
        or prior.frozen.UNSAFE.search(prefix)
        or src["listener"] == "the " + speaker
    ):
        return False
    # Consume the complete complement. No suffixes about who spoke,
    # publication, timing or authenticity may be dropped.
    body = prior._END.sub("", _METHOD.sub("", follow[authority.end() :]))
    if truth := _TRUTH.fullmatch(body):
        body = truth[1]
    claim = _CONTENT.fullmatch(body) or re.fullmatch(_CLAIM, body)
    if not claim:
        return False
    owner = claim["owner"]
    return owner == speaker if owner else not src["listener"]


def infer(model, text):
    trace = prior.infer(model, text)
    if len(trace) != 1 or not trace[0]["frame"]:
        return trace
    m = trace[0]
    a, b = m["span"]
    # The same six-field reading must be explicit within the licensed span.
    frame = parse(text[a:b] + ".")
    if not frame:
        return trace
    suffix = re.fullmatch(r'\."?\s+([^.!?;]+)\.', text[b:])
    if not suffix:
        return trace
    prefix = text[:a].strip().removesuffix('"').strip().lower()
    follow = suffix[1].lower()
    if not _INTRO.fullmatch(prefix):
        return trace
    if _bound(prefix, follow):
        m.update(
            scope="asserted",
            frame=frame,
            warrant={
                "span": [b + suffix.start(1), b + suffix.end(1)],
                "sign": 1,
                "verified": False,
            },
        )
        m.pop("limitation", None)
    elif m.get("warrant"):
        # Do not inherit a lexical owner match to a listener or a bystander.
        m.update(scope="defer", frame=frame)
        m.pop("warrant")
    return trace


def _compare(rows, guards, model):
    result = {}
    for name, read in (("recovery", prior.infer), ("probe", infer)):

        def predict(text, read=read):
            return [m["frame"] for m in accepted(read(model, text))]

        predictions = {r[k]: predict(r[k]) for r in rows for k in TRIPLE}
        result[name] = _split(rows, predictions, TRIPLE)
        result[name]["main_controls"] = {
            "n": len(guards),
            "false_alarm": sum(bool(predict(t)) for t in guards),
        }
        complete = [
            predictions[r["asserted"]] == [r["fact"]]
            and not predictions[r["uncertain"]]
            and not predictions[r["unrelated"]]
            for r in rows
        ]
        if name == "recovery":
            before = complete
        else:
            result["repairs"] = sum(
                b and not a for a, b in zip(before, complete, strict=True)
            )
            result["losses"] = sum(
                a and not b for a, b in zip(before, complete, strict=True)
            )
    return result


def audit(paths):
    model = prior.fit()
    result = {}
    for name, path in zip(PANELS, paths, strict=True):
        root = ROOT if name == "primary" else ROOT / name
        manifest = load(root / "inventory.json")
        if (
            sha(path / "warrants.json") != manifest["archive"]["warrants.json"]
            or sha(path / "panel.json") != manifest["panel"]
        ):
            raise ValueError("unrecognized input " + name)
        rows = load(path / "warrants.json")
        guards = [
            r["text"]
            for r in load(path / "panel.json")
            if r["type"] in {"guard", "empty"} and not r["facts"]
        ]
        if len(rows) != 48 or len(guards) != 176:
            raise ValueError("incomplete panel")
        result[name] = _compare(rows, guards, model)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path, nargs=4, required=True, metavar=PANELS)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = audit(args.private)
    if args.output:
        save(args.output, result)
    elif result != load(ROOT / "warrant-probe.json"):
        raise ValueError("warrant probe drift")
    print(
        json.dumps(
            {
                k: [
                    v["recovery"]["all"]["complete"],
                    v["probe"]["all"]["complete"],
                    v["repairs"],
                    v["losses"],
                    v["probe"]["main_controls"]["false_alarm"],
                    v["probe"]["all"]["uncertain"]["false_alarm"],
                    v["probe"]["all"]["unrelated"]["false_alarm"],
                ]
                for k, v in result.items()
            }
        )
    )
