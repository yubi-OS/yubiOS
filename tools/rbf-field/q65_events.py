"""Q65 source-assisted transfer proposals. Require the same frame on the span menu."""

import ssm
from q61_events import _EventOnly, _NonEvent
from q61_sources import carrier
from q63_predicate import AllVerbs
from q64_events import readback
from q64_ledger import review
from q64b_events import Bound
from q64b_panel import accepted
from q65_source import infer


def decode(
    text,
    model,
    generator,
    cache,
    *,
    guarded=False,
    qualified=False,
    q65b=False,
    q65c=False,
    q65d=False,
    q65e=False,
    complement=False,
    recovery=False,
    commitment=False,
    evidence_scope=False,
    evidence=False,
):
    if not isinstance(text, str) or not text.strip() or len(text) > 4096:
        raise ValueError("expected report of up to 4096 characters")
    if cache is None:
        raise ValueError("Q65 events requires span feedback")
    if q65e or q65d or complement or recovery:
        if (
            (sum((q65e, q65d, complement, recovery)) > 1)
            or evidence_scope
            or commitment
            or q65c
            or evidence
            or qualified
            or guarded
            or q65b
        ):
            raise ValueError("choose one Q65 source variant")
        if q65e:
            from q65e_source import infer as warranted
        elif recovery:
            from q65d_recovery import infer as warranted
        elif complement:
            from q65d_complement import infer as warranted
        else:
            from q65d_source import infer as warranted

        trace = warranted(model, text)
        selector = (
            "bound-q65e"
            if q65e
            else "bound-q65d-recovery"
            if recovery
            else "bound-q65d-complement"
            if complement
            else "bound-q65d"
        )
    elif evidence_scope:
        if commitment or q65c or evidence or qualified or guarded or q65b:
            raise ValueError("choose one Q65 source variant")
        from q65c_evidence import infer as evidence_checked

        trace = evidence_checked(model, text)
        selector = "bound-q65c-evidence"
    elif commitment:
        if q65c or evidence or qualified or guarded or q65b:
            raise ValueError("choose one Q65 source variant")
        from q65c_commitment import infer as checked_infer

        trace = checked_infer(model, text)
        selector = "bound-q65c-commitment"
    elif q65c:
        if evidence or qualified or guarded or q65b:
            raise ValueError("choose one Q65 source variant")
        from q65c_source import infer as selective_infer

        trace = selective_infer(model, text)
        selector = "bound-q65c"
    elif evidence:
        if guarded or qualified or q65b:
            raise ValueError("choose one Q65 source variant")
        from q65b_evidence import infer as evidence_infer

        trace = evidence_infer(model, text)
        selector = "bound-q65b-evidence"
    elif q65b:
        if guarded or qualified:
            raise ValueError("Q65b cannot be combined with another source variant")
        from q65b_source import infer as specialist_infer

        trace = specialist_infer(model, text)
        selector = "bound-q65b"
    elif qualified:
        from q65_qualify import infer as qualified_infer

        trace = qualified_infer(model, text)
        selector = "bound-q65-qualified"
    elif guarded:
        from q65_caution import infer as cautious_infer

        trace = cautious_infer(model, text)
        selector = "bound-q65-guarded"
    else:
        trace = infer(model, text)
        selector = "bound-q65"
    events = []
    for m in accepted(trace):
        start, end = m["span"]
        key = carrier(text, start, end)
        row = cache.get([key])[key]
        event = {
            "span": [start, end],
            "text": text[start:end],
            "status": "unsupported",
            "selection": None,
            "readback": None,
            "verified": False,
        }
        try:
            pick = ssm.decode(
                row, AllVerbs(_EventOnly(generator)), cache, selector=Bound(m["frame"])
            )["selected"]
        except _NonEvent:
            pass
        else:
            event.update(
                selection=dict(pick, selector=selector),
                readback=readback(pick["frame"], cache),
                status="proposed",
            )
        events.append(event)
    frames = [e["selection"]["frame"] if e["selection"] else None for e in events]
    return {
        "scope": trace,
        "events": events,
        "evidence": review(text, frames),
        "verified": False,
    }
