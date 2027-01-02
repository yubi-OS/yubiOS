"""End-to-end opt-in Q64 source inference. Preserve separate, unverified roles."""

import numpy as np
import ssm
from q61_events import _EventOnly, _NonEvent
from q61_sources import carrier
from q63_predicate import AllVerbs
from q64_ledger import review
from q64_panel import spans
from q64_run import passive
from ssm_arch_reader import receiver


def readback(frame, cache):
    text, *refs = passive(frame)
    bank = cache.get([text, *refs])
    received = receiver(np.stack([bank[t] for t in refs]))(bank[text])
    names = sorted((frame["actor"], frame["recipient"]))
    return {
        **received,
        "actor": names[received["sender"]],
        "text": text,
        "references": refs,
    }


def decode(text, fitted, generator, cache, router):
    if not isinstance(text, str) or not text.strip() or len(text) > 4096:
        raise ValueError("expected a nonempty report of up to 4096 characters")
    trace = spans(text, fitted)
    events = []
    for a, b in trace["accepted"]:
        key = carrier(text, a, b)
        x = cache.get([key])[key]
        event = {
            "span": [a, b],
            "text": text[a:b],
            "selection": None,
            "readback": None,
            "verified": False,
        }
        try:
            result = ssm.decode(
                x, AllVerbs(_EventOnly(generator)), cache, selector=router
            )
        except _NonEvent:
            pass
        else:
            event["selection"] = result["selected"]
            event["readback"] = readback(result["selected"]["frame"], cache)
        events.append(event)
    frames = [e["selection"]["frame"] if e["selection"] else None for e in events]
    return {
        "scope": trace,
        "events": events,
        "evidence": review(text, frames),
        "verified": False,
    }
