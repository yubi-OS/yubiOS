"""SSM Q65e. Preserve source bytes or propose unverified events and captions.

Examples (use --help after a command for its arguments)
  python ssm.py constants
  python ssm.py transfer
  python ssm.py pi-phi
  python ssm.py archimedes
  python ssm.py archimedes --read query.f32 sender0.f32 sender1.f32
  python ssm.py pack source.txt out.ssm --embedding source.f32
  python ssm.py unpack out.ssm recovered.txt recovered.f32
  python ssm.py decode source.f32 --weights .
  python ssm.py decode source.f32 --weights . --cache cache.json
  python ssm.py decode source.f32 --weights . --cache cache.json --selector cosine
  python ssm.py events report.txt --weights . --cache cache.json
  python ssm.py judge passage.f32 claim.f32 --weights . --cache cache.json
  python ssm.py write pair.json record.sse --cache cache.json
  python ssm.py read record.sse --weights . --strict
  python ssm.py read record.sse --events
  python ssm.py discover journal.json --policy value --budget 62
  python ssm.py check-transfer pair.json

Bare inputs are 1,024 little-endian float32 BGE-M3 CLS coordinates. A cache
contains a JSON array of unique strings and a same-stem .f32 matrix in that
order. Use generated options for decode and judge. Include selected passage
windows for the learned judge. Use the supplied pair and passage windows for
write. A cache lookup never adds candidates. Network access requires an
explicit --cloudflare option. The standard kit uses Q65e on 29 event offers.
Use --selector q65e-nine for a smaller cache. Direction-only kits use Q56.
Without feedback decode returns proposals only. A missing key is an error.
Pass --selector cosine to replay Q55b or --selector q56 to require Q56.
Use --selector projected for the optional signed reader. It needs the Q56
weights and five extra swap keys for a non-anchored event.
Use --selector relative to add two relative-clause probes after projection.
Use --selector linear59 or focus with q59-focus.npz and the same extra probes.
Use --selector joint60 for the Q60 model trained on 1,536 reference reports.
It requires q60.npz and the original Q56 feedback keys.
Use --selector q62 with q62.npz to expand event menus to thirteen captions.
Use --selector q62b with q62.npz and q62-presence.npy for guarded verb fusion.
Use --selector q63 with Q62b weights plus q63-background.npy for all six
verbs. Use --selector q62b-wide for the wider Q62b control with that kit.
Events --scoped-q63 uses the Q63 selector with source link cues.
Use events to propose up to two transfers from source text. Each predicted
span needs its carrier and feedback keys. Q65e is the default source reader.
Pass events --q61 to reproduce the earlier Q61 boundaries and Q56 selection.
Pass events --modifiers to try the separate adverb-augmented boundary fit.
Use events --scoped with q62.npz to retain separate mentions, assertion
scope and possible groupings. Use --scoped-local for Q62b with local
identity cues. None of these modes verifies an event.
Use --selector q64 to combine Q56 and wide Q62b with frozen field gates.
Use events --q64 for assertion spans, separate roles and passive readback.
Use --selector q64b for single-vector polarity or events --q64b for source binding.
Use --selector q65 for 29 options or q65-nine for the original nine.
Use --selector q65e or q65e-nine for Q65e and events --q65e for its source reader.
Use --selector q65d-confirm or q65d-confirm-nine for the confirmation trial.
Use --selector q65d-dual or q65d-dual-nine for the validation trial.
Use events --q65d-recovery for the source recovery trial.
Use events --q65d-complement for explicit complement matching.
Use --selector q65d or q65d-nine for constrained participant scoring.
Use events --q65d for proposition-specific corroboration.
Use --selector q65c-calibrated or q65c-calibrated-nine for corrected low-competition verbs.
Use --selector q65c or q65c-nine for selective field updates.
Use events --q65c-evidence for the subsequent evidential scope check.
Use events --q65c-commitment for the additional source veto.
Use events --q65c to check commitment in the source before span binding.
Use --selector q65b for the low-competition verb specialist on 29 options
or q65b-nine to retain Q56's sender on the original nine options.
Use events --q65b-evidence for the supplemental evidence veto.
Use events --q65b for source scope checks before span and passive readback.
Use events --q65 for conservative source binding and separate passive readback.
Use --selector q65-guarded for 29 options with a clean verb safeguard, or
q65-guarded-nine to preserve Q56's sender on the original nine options.
Use events --q65-guarded to defer additional uncertain transfer statements.
Use events --q65-qualified to retain evidence windows for qualified denials
and estimates of probability without emitting unrestricted claims.
Use discover --q64 to retain the labeled feasible support in transit.
Use discover for a closed Q59 inventory. The caller must authenticate the manifest.
For check-transfer provide premise and claim strings, optionally two captions,
in one JSON object. Only the matched transfer grammar is supported.
"""

import argparse
import json
import sys
from copy import deepcopy
from pathlib import Path
from zipfile import BadZipFile

import numpy as np
import ssm_codec
import ssm_pair
from q53_model import load_weights
from q54_model import classify
from q55_logic import solve


def _vectors(rows, size):
    matrix = np.asarray(rows)
    if matrix.dtype.kind not in "fi" or matrix.shape != (size, 1024):
        raise ValueError("expected one 1,024-coordinate vector per string")
    matrix = matrix.astype("<f4", copy=False)
    if (
        not np.isfinite(matrix).all()
        or (np.linalg.norm(matrix.astype(float), axis=1) < 1e-8).any()
    ):
        raise ValueError("expected finite nonzero embeddings")
    return matrix


class Embeddings:
    """Get only embeddings of requested strings. No silent live fallback."""

    def __init__(self, cache, live):
        if (cache is not None) == live:
            raise ValueError("choose one of --cache or --cloudflare")
        self.live = live
        self.bank = {}
        if cache is not None:
            if cache.suffix != ".json":
                raise ValueError("expected a .json cache and same-stem .f32 matrix")
            labels = json.loads(cache.read_text(encoding="utf-8"))
            if (
                not isinstance(labels, list)
                or not labels
                or not all(isinstance(s, str) and s.strip() for s in labels)
                or len(set(labels)) != len(labels)
            ):
                raise ValueError(
                    "cache index must be an array of unique nonblank strings"
                )
            path = cache.with_suffix(".f32")
            if path.stat().st_size != len(labels) * 4096:
                raise ValueError("cache matrix length mismatch")
            x = np.fromfile(path, dtype="<f4").reshape(-1, 1024)
            self.bank.update(zip(labels, _vectors(x, len(labels)), strict=True))

    def get(self, strings):
        needed = list(dict.fromkeys(strings))
        if not needed or not all(isinstance(t, str) and t.strip() for t in needed):
            raise ValueError("expected nonempty text")
        missing = [s for s in needed if s not in self.bank]
        if missing:
            if not self.live:
                raise ValueError(
                    f"offline cache missing {len(missing)} required text(s)"
                )
            from ssm_text import cloudflare

            rows = _vectors(cloudflare(missing), len(missing))
            self.bank.update(zip(missing, rows, strict=True))
        return {s: self.bank[s] for s in needed}


def _selector_mode(mode, weights):
    """Resolve before choosing a menu. Never adapt to cache contents or scores."""
    if mode != "auto":
        return mode
    # The ordinary 50-file kit supplies polarity. Q65e loads its remaining
    # fitted heads from the checkout. Damaged models must fail in the reader.
    if (weights / "q64b-sign.json").exists():
        return "q65e"
    return "q56" if (weights / "direction.npz").exists() else "cosine"


def _selector(mode, weights):
    mode = _selector_mode(mode, weights)
    if mode not in (
        "cosine",
        "q56",
        "projected",
        "relative",
        "focus",
        "linear59",
        "joint60",
        "q62",
        "q62b",
        "q63",
        "q62b-wide",
        "q64",
        "q64b",
        "q65",
        "q65-nine",
        "q65b",
        "q65b-nine",
        "q65c",
        "q65d",
        "q65d-confirm",
        "q65d-dual",
        "q65e",
        "q65c-nine",
        "q65d-nine",
        "q65d-confirm-nine",
        "q65d-dual-nine",
        "q65e-nine",
        "q65c-calibrated",
        "q65c-calibrated-nine",
        "q65-guarded",
        "q65-guarded-nine",
    ):
        raise ValueError("unknown selector")
    if mode == "cosine":
        return None
    file = weights / "direction.npz"
    if not file.is_file():
        raise ValueError(f"Q56 requires {file}")
    if mode in ("q65e", "q65e-nine"):
        from q53_data import load, sha
        from q65e_reader import ROOT, Reader

        if sha(file) != load(ROOT / "fit.json")["q56"]:
            raise ValueError("Q65e direction checkpoint mismatch")
        return Reader(weights)
    if mode in ("q65d-dual", "q65d-dual-nine"):
        from q65d_dual_reader import Reader

        return Reader(weights)
    if mode in ("q65d-confirm", "q65d-confirm-nine"):
        from q65d_confirm_reader import Reader

        return Reader(weights)
    if mode in ("q65d", "q65d-nine"):
        from q65d_reader import Reader

        return Reader(weights)
    if mode in ("q65c-calibrated", "q65c-calibrated-nine"):
        from q65c_final_reader import Reader

        return Reader(weights)
    if mode in ("q65c", "q65c-nine"):
        from q65c_reader import Reader

        return Reader(weights)
    if mode in ("q65b", "q65b-nine"):
        from q65b_reader import Reader

        return Reader(weights)
    if mode in ("q65-guarded", "q65-guarded-nine"):
        from q65_guarded import Guarded

        return Guarded(weights)
    if mode in ("q65", "q65-nine"):
        from q65_reader import Reader

        return Reader(weights)
    if mode == "q64b":
        from q64b_sign import SignRouter

        return SignRouter(weights)
    if mode == "q64":
        from q64_reader import Router

        return Router(weights)
    if mode in ("q63", "q62b-wide"):
        from q63_predicate import Predicate

        return Predicate(weights, "wide" if mode == "q62b-wide" else "q63")
    if mode == "q62b":
        from q62_fusion import Fusion

        return Fusion(weights)
    if mode == "q62":
        from q62_selector import Reader

        return Reader(weights)
    if mode == "joint60":
        from q60_selector import Joint

        return Joint(weights)
    if mode in ("linear59", "focus"):
        from q59m_focus import Focus

        return Focus(weights, mode)
    if mode == "relative":
        from turn_relative import Relative

        return Relative(weights)
    if mode == "projected":
        from turn_select import Projected

        return Projected(weights)
    from q56_select import Selector

    return Selector(weights)


def _pick(row, proposal, vectors, selector, embeddings=None):
    """Keep the candidate list fixed and guard on the actual selected cosine."""
    from q54_decoder import unit
    from q55_generate import select

    if selector is None:
        return {**select(row, proposal, vectors), "selector": "cosine"}
    extra = (
        {"embeddings": embeddings}
        if getattr(selector, "needs_mirrors", False) is True
        else {}
    )
    choice = selector.select(row, deepcopy(proposal), vectors, **extra)
    i = choice["index"]
    options = proposal["options"]
    if (
        type(i) is not int
        or not 0 <= i < len(options)
        or choice["caption"] != options[i]["text"]
        or choice["frame"] != options[i]["frame"]
        or choice["route"] != proposal["route"]
        or choice["verified"] is not False
    ):
        raise ValueError("selector returned an invalid candidate")
    cosine = float(unit(vectors[i])[0] @ unit(row)[0])
    if not np.isclose(choice["cosine"], cosine, rtol=0, atol=1e-10):
        raise ValueError("selected cosine disagrees with the candidate embedding")
    return choice


def decode(row, generator, embeddings=None, *, selector=None):
    """Generate first. Neither option membership nor order depends on the cache."""
    if selector is not None and embeddings is None:
        raise ValueError("selection requires feedback")
    proposal = generator.propose(row)
    selected = None
    if embeddings is not None:
        texts = [o["text"] for o in proposal["options"]]
        bank = embeddings.get(texts)
        selected = _pick(
            row, proposal, np.stack([bank[t] for t in texts]), selector, embeddings
        )
    return {**proposal, "selected": selected, "verified": False}


MATCH_FLOOR = 0.9995


def eligible(selected):
    """A high similarity filter, not an identity test or a calibrated probability."""
    return selected["frame"] is not None and selected["cosine"] >= MATCH_FLOOR


def judge(
    premise, claim, generator, embeddings, weights, conservative=False, *, selector=None
):
    """Decode each endpoint independently and explain the conditional verdict."""
    if embeddings is None:
        raise ValueError("judgment requires feedback")
    left = decode(premise, generator, embeddings, selector=selector)
    right = decode(claim, generator, embeddings, selector=selector)
    a, b = left["selected"], right["selected"]
    if conservative and not (eligible(a) and eligible(b)):
        return {
            "decision": "abstain",
            "reader": "deferred",
            "reason": "Need a source record for at least one endpoint.",
            "premise": left,
            "claim": right,
            "verified": False,
        }
    if a["frame"] is not None and b["frame"] is not None:
        route = "event"
        evidence = solve([a["frame"]], b["frame"])
    else:
        route = "learned"
        p, h = a["caption"], b["caption"]
        bank = embeddings.get(ssm_pair.texts(p, h))
        hybrid = load_weights(weights / "hybrid.npz")
        with np.load(weights / "contrast.npz", allow_pickle=False) as fp:
            evidence = classify(p, h, bank, hybrid, dict(fp))
    return {
        "decision": evidence["prediction"],
        "reader": route,
        "evidence": evidence,
        "premise": left,
        "claim": right,
        "verified": False,
    }


def _source(parser, required, description):
    flags = parser.add_mutually_exclusive_group(required=required)
    flags.add_argument(
        "--cache", type=Path, help="Offline JSON text list and same-stem .f32 matrix"
    )
    flags.add_argument("--cloudflare", action="store_true", help=description)


def _write_pair(args, embeddings):
    if args.dst.exists():
        raise FileExistsError(args.dst)
    obj = json.loads(args.pair.read_text(encoding="utf-8"))
    if not isinstance(obj, dict) or set(obj) != {"passage", "claim"}:
        raise ValueError("expected a JSON object with passage and claim")
    p, h = obj["passage"], obj["claim"]
    bank = embeddings.get(ssm_pair.texts(p, h))
    payload = ssm_pair.write_pair(p, h, bank, args.compact)
    ssm_codec._write([(args.dst, payload)])


CODEC = {
    "pack": "Store UTF-8 and its vector in one SSM1 packet",
    "unpack": "Restore UTF-8 and vector from SSM1",
    "embed": "Encode a text with Cloudflare BGE-M3 CLS",
    "armor": "Store the vector as printable RBF1",
    "unarmor": "Recover a vector from printable RBF1",
}


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if args and args[0] == "archimedes":
        import ssm_archimedes

        return ssm_archimedes.main(args[1:])
    if args and args[0] == "pi-phi":
        import ssm_pi_phi

        return ssm_pi_phi.main(args[1:])
    if args and args[0] == "transfer":
        import ssm_cross_study

        return ssm_cross_study.main(args[1:])
    if args and args[0] == "constants":
        import ssm_constants

        return ssm_constants.main(args[1:])
    if args and args[0] in CODEC:
        return ssm_codec.main(args)
    if args and args[0] == "read":
        if "--events" not in args:
            return ssm_pair.main(args)
        events = argparse.ArgumentParser(prog="ssm.py read")
        events.add_argument("source", type=Path)
        events.add_argument("--events", action="store_true")
        r = events.parse_args(args[1:])
        from q55b_generate import parse

        try:
            p, h, _ = ssm_pair.read_pair(r.source.read_bytes())
            a, b = parse(p), parse(h)
            proof = solve([a], b) if a and b else None
            print(
                json.dumps(
                    {
                        "passage": p,
                        "claim": h,
                        "decision": proof["prediction"] if proof else "abstain",
                        "reader": "source_event",
                        "evidence": proof,
                        "verified": False,
                    }
                )
            )
            return 0
        except (OSError, ValueError) as exc:
            print(f"ssm: {exc}", file=sys.stderr)
            return 2
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        allow_abbrev=False,
    )
    modes = parser.add_subparsers(dest="mode", required=True)
    for name, help_text in {
        **CODEC,
        "archimedes": "Replay G5 or compare one query with two ordered references",
        "pi-phi": "Check the pi_phi information, geometry and signed transfer results",
        "transfer": "Replay the seven cross-grammar tests or read a registered journal",
        "constants": "Replay G1–G4 constraints, phase and information diagnostics",
        "read": "Classify one stored source pair offline",
    }.items():
        modes.add_parser(name, help=help_text, add_help=False)
    write = modes.add_parser(
        "write",
        allow_abbrev=False,
        help="Store a passage and claim with embeddings and sentence windows",
    )
    write.add_argument(
        "pair", type=Path, help="JSON object containing passage and claim strings"
    )
    write.add_argument("dst", type=Path, help="New SSE1 output path")
    write.add_argument(
        "--compact", action="store_true", help="Keep source text and quantize vectors"
    )
    _source(write, True, "Send passage, claim and windows to Cloudflare for embedding")
    extract = modes.add_parser(
        "events",
        allow_abbrev=False,
        help="Propose unverified transfers from source text",
        description="Q65e checks assertion scope and requires exact span binding. Use --q61 for per-span Q56 selection. Offsets are half-open character intervals in the original UTF-8 report.",
    )
    extract.add_argument(
        "report", type=Path, help="UTF-8 report, up to 4096 characters"
    )
    variants = extract.add_mutually_exclusive_group()
    extract.set_defaults(event_reader="q65e")

    def variant(name, help_text):
        variants.add_argument(
            "--" + name,
            dest="event_reader",
            action="store_const",
            const=name,
            help=help_text,
        )

    variant("q61", "Use Q61 event boundaries and Q56 on the original nine offers.")
    variant(
        "q65e", "Check corroboration and assertion scope with the Q65e source reader."
    )
    variant(
        "q65d-recovery",
        "Keep direct and time-scoped claims separate from reported evidence.",
    )
    variant(
        "q65d-complement",
        "Require the evidence complement to support the selected proposition.",
    )
    variant("q65d", "Bind only supported propositions to span candidates.")
    variant(
        "q65c-evidence",
        "Check whether the evidence predicate itself is asserted before binding.",
    )
    variant(
        "q65c-commitment",
        "Require evidence of commitment before asking for a Q65c span.",
    )
    variant(
        "q65c", "Apply Q65c commitment checks before span binding and passive readback."
    )
    variant(
        "q65b-evidence",
        "Defer weak evidence about a transfer before requesting a Q65b span.",
    )
    variant(
        "q65b",
        "Apply Q65b scope and qualification checks before 29-option span binding and passive readback.",
    )
    variant(
        "q65-qualified",
        "Also retain limiting source words and defer probability estimates or restricted denials.",
    )
    variant(
        "q65-guarded",
        "Apply the Q65 uncertainty check before requesting span feedback.",
    )
    variant(
        "q65", "Conservative source binding with an independent 29-option span check."
    )
    variant(
        "q64b",
        "Bind each asserted predicate to its arguments and polarity, checking the 29 captions and passive references.",
    )
    variant(
        "q64",
        "Combine assertion scope, field selection and G5 sender readback. Requires Q63 kit and passive references.",
    )
    variant(
        "scoped-q63",
        "Q63 event identity and six verbs per span. Requires Q62b weights and q63-background.npy.",
    )
    variant(
        "scoped-local",
        "Q62b with local identity cues and guarded verb fusion. Also requires q62-presence.npy.",
    )
    variant(
        "scoped",
        "Q62 scope, identity and thirteen candidates per mention. Requires q62.npz.",
    )
    variant(
        "modifiers",
        "Experimental boundary fit with adverbs. Assertion scope remains limited.",
    )
    extract.add_argument(
        "--weights",
        type=Path,
        required=True,
        help="SSM generator weights. The legacy --q61 route also needs direction.npz.",
    )
    _source(
        extract,
        True,
        "Send wrapped source spans and generated captions to Cloudflare for embedding",
    )
    for name, desc in [
        (
            "decode",
            "Propose sentences for one bare vector. Add --cache or --cloudflare to select one.",
        ),
        (
            "judge",
            "Judge two independently decoded vectors. Event reasoning assumes one total for each actor, recipient, verb and item. All generated judgments are unverified.",
        ),
    ]:
        sub = modes.add_parser(name, help=desc, description=desc, allow_abbrev=False)
        sub.add_argument(
            "vector", type=Path, help="Bare vector (.f32), premise for judge"
        )
        if name == "judge":
            sub.add_argument("claim", type=Path, help="Bare claim vector (.f32)")
            sub.add_argument(
                "--conservative",
                action="store_true",
                help="Abstain unless both vectors return event frames at cosine >= 0.9995. This filter cannot verify a fact.",
            )
        sub.add_argument(
            "--weights",
            type=Path,
            required=True,
            help="Standard SSM weights for Q65e, or a legacy generator kit.",
        )
        sub.add_argument(
            "--selector",
            choices=(
                "auto",
                "cosine",
                "q56",
                "projected",
                "relative",
                "focus",
                "linear59",
                "joint60",
                "q62",
                "q62b",
                "q63",
                "q62b-wide",
                "q64",
                "q64b",
                "q65",
                "q65-nine",
                "q65b",
                "q65b-nine",
                "q65c",
                "q65d",
                "q65d-confirm",
                "q65d-dual",
                "q65e",
                "q65c-nine",
                "q65d-nine",
                "q65d-confirm-nine",
                "q65d-dual-nine",
                "q65e-nine",
                "q65c-calibrated",
                "q65c-calibrated-nine",
                "q65-guarded",
                "q65-guarded-nine",
            ),
            default="auto",
            help="Auto uses Q65e with the standard kit, Q56 with only direction and cosine with neither head. Joint60 uses q60.npz with the original keys. Projected adds five swap keys per unanchored event. Relative adds two more probes. Q62 and Q62b use thirteen event candidates. Q63, q62b-wide, q64, q64b, q65, q65b, q65c, q65d, q65d-confirm, q65d-dual, q65e, q65c-calibrated and q65-guarded use 29. Q65-nine, q65b-nine, q65c-nine, q65d-nine, q65d-confirm-nine, q65d-dual-nine, q65e-nine, q65c-calibrated-nine and q65-guarded-nine use nine. Install the standard kit with ssm_weights.py --install DIR. Explicit selection requires --cache or --cloudflare.",
        )
        _source(
            sub,
            name == "judge",
            "Send generated options and any required windows to Cloudflare for feedback",
        )
    check = modes.add_parser(
        "check-transfer",
        help="Check two matched source assertions and optional captions",
    )
    check.add_argument("pair", type=Path)
    from q59d_reader import POLICIES, discover

    reader = modes.add_parser(
        "discover", help="Read a closed event inventory with a caller-trusted manifest"
    )
    reader.add_argument(
        "--q64",
        action="store_true",
        help="Transport exact labeled support with each completed proof",
    )
    reader.add_argument("bundle", type=Path)
    reader.add_argument("--policy", choices=POLICIES, default="value")
    reader.add_argument("--budget", type=int, default=102)
    a = parser.parse_args(args)
    try:
        if a.mode == "check-transfer":
            from q59m_verify import judge as check_pair

            pair = json.loads(a.pair.read_text(encoding="utf-8"))
            if (
                not isinstance(pair, dict)
                or set(pair)
                not in ({"premise", "claim"}, {"premise", "claim", "captions"})
                or ("captions" in pair and not isinstance(pair["captions"], list))
            ):
                raise ValueError("expected premise, claim and optional caption pair")
            evidence = check_pair(**pair)
            print(
                json.dumps(
                    {
                        "decision": evidence["prediction"] if evidence else "defer",
                        "reader": "matched_source",
                        "evidence": evidence,
                        "verified": False,
                    }
                )
            )
            return 0
        if a.mode == "discover":
            bundle = json.loads(a.bundle.read_text(encoding="utf-8"))
            reader = discover
            if a.q64:
                from q64_ledger import acquire

                reader = acquire
            answer = reader(bundle, policy=a.policy, budget=a.budget)
            print(json.dumps(answer))
            return 0
        embeddings = (
            Embeddings(a.cache, a.cloudflare) if a.cache or a.cloudflare else None
        )
        if a.mode == "write":
            _write_pair(a, embeddings)
            return 0
        if a.mode == "events":
            from q55b_generate import Generator
            from q61_events import decode_events

            with a.report.open("r", encoding="utf-8", newline="") as report:
                text = report.read(4097)
            reader = a.event_reader
            if reader.startswith("q65"):
                from q65_events import decode as read_q65

                if reader == "q65e":
                    from q65e_source import fit
                elif reader == "q65d-recovery":
                    from q65d_recovery import fit
                elif reader == "q65d-complement":
                    from q65d_complement import fit
                elif reader == "q65d":
                    from q65d_source import fit
                elif reader.startswith("q65c"):
                    from q65c_source import fit
                elif reader.startswith("q65b"):
                    from q65b_source import fit
                else:
                    from q65_source import fit

                result = read_q65(
                    text,
                    fit(),
                    Generator(a.weights),
                    embeddings,
                    guarded=reader == "q65-guarded",
                    qualified=reader == "q65-qualified",
                    q65b=reader == "q65b",
                    q65c=reader == "q65c",
                    q65d=reader == "q65d",
                    q65e=reader == "q65e",
                    complement=reader == "q65d-complement",
                    recovery=reader == "q65d-recovery",
                    commitment=reader == "q65c-commitment",
                    evidence_scope=reader == "q65c-evidence",
                    evidence=reader == "q65b-evidence",
                )
                print(json.dumps(result, ensure_ascii=False, allow_nan=False))
                return 0
            if reader == "q64b":
                from q64b_bind import fit
                from q64b_events import decode as read_bound

                result = read_bound(text, fit(), Generator(a.weights), embeddings)
                print(json.dumps(result, ensure_ascii=False, allow_nan=False))
                return 0
            if reader == "q64":
                from q64_events import decode as read_source
                from q64_panel import models

                result = read_source(
                    text,
                    models(),
                    Generator(a.weights),
                    embeddings,
                    _selector("q64", a.weights),
                )
                print(json.dumps(result, ensure_ascii=False, allow_nan=False))
                return 0
            if reader.startswith("scoped"):
                from q62_context import fit
                from q62_events import decode_scoped
                from q62_identity import relation_model

                options = {}
                mode = "q62b" if reader == "scoped-local" else "q62"
                if reader == "scoped-q63":
                    from q63_identity import predict
                    from q63_predicate import AllVerbs

                    mode = "q63"
                    options = {"relation_reader": predict, "candidates": AllVerbs}
                result = decode_scoped(
                    text,
                    fit(),
                    Generator(a.weights),
                    embeddings,
                    _selector(mode, a.weights),
                    identity_model=relation_model()
                    if reader == "scoped-local"
                    else None,
                    **options,
                )
                print(json.dumps(result, ensure_ascii=False, allow_nan=False))
                return 0
            if reader == "modifiers":
                from q61_modifier import fit
            else:
                from q61_boundary import fit

            result = decode_events(
                text,
                fit(),
                Generator(a.weights),
                embeddings,
                _selector("q56", a.weights),
            )
            print(json.dumps(result, ensure_ascii=False, allow_nan=False))
            return 0
        if embeddings is None and a.selector != "auto":
            raise ValueError("--selector needs --cache or --cloudflare")
        mode = _selector_mode(a.selector, a.weights)
        selector = _selector(mode, a.weights) if embeddings is not None else None
        import torch
        from q55b_generate import Generator

        torch.set_num_threads(1)
        x = ssm_codec._raw(a.vector)
        generator = Generator(a.weights)
        if mode in ("q62", "q62b"):
            from q62_events import Expanded

            generator = Expanded(generator)
        if mode in (
            "q63",
            "q62b-wide",
            "q64",
            "q64b",
            "q65",
            "q65b",
            "q65c",
            "q65d",
            "q65d-confirm",
            "q65d-dual",
            "q65e",
            "q65c-calibrated",
            "q65-guarded",
        ):
            from q63_predicate import AllVerbs

            generator = AllVerbs(generator)
        if a.mode == "decode":
            result = decode(x, generator, embeddings, selector=selector)
        else:
            result = judge(
                x,
                ssm_codec._raw(a.claim),
                generator,
                embeddings,
                a.weights,
                a.conservative,
                selector=selector,
            )
        print(json.dumps(result, ensure_ascii=False, allow_nan=False))
    except (
        ValueError,
        KeyError,
        TypeError,
        OSError,
        ImportError,
        RuntimeError,
        BadZipFile,
    ) as exc:
        print(f"ssm: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
