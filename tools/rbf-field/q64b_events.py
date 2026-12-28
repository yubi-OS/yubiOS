"""Q64b experimental source reader. Bind supported fields inside an event menu."""

import ssm
from q54_decoder import unit
from q61_events import _EventOnly, _NonEvent
from q61_sources import carrier
from q63_predicate import AllVerbs
from q64_events import readback
from q64_ledger import review
from q64b_bind import infer
from q64b_panel import accepted


def compatible(options, frame):
    """Admit exact six-field proposals only. Never silently relabel a different payload."""
    return [j for j, o in enumerate(options) if o["frame"] == frame]


class Bound:
    """Choose only a caption supported by both the literal span and the generator."""

    def __init__(self, frame):
        self.frame = frame

    def select(self, row, proposal, vectors):
        opts = proposal["options"]
        choices = compatible(opts, self.frame)
        if not choices:
            raise _NonEvent
        cos = unit(vectors) @ unit(row)[0]
        i = max(choices, key=lambda k: (cos[k], -k))
        return {
            "index": i,
            "frame": opts[i]["frame"],
            "caption": opts[i]["text"],
            "reason": "source-binding",
            "selector": "bound-q64b",
            "route": "event",
            "cosine": float(cos[i]),
            "verified": False,
        }


def decode(text, model, generator, cache):
    """One unedited report. Keep unresolved mentions for inspection."""
    if cache is None:
        raise ValueError("source binding requires embedding feedback")
    trace = infer(model, text)
    events = []
    for mention in accepted(trace):
        start, end = mention["span"]
        key = carrier(text, start, end)
        x = cache.get([key])[key]
        event = {
            "span": [start, end],
            "text": text[start:end],
            "selection": None,
            "readback": None,
            "verified": False,
            "status": "unsupported",
        }
        try:
            result = ssm.decode(
                x,
                AllVerbs(_EventOnly(generator)),
                cache,
                selector=Bound(mention["frame"]),
            )
        except _NonEvent:
            pass
        else:
            choice = result["selected"]
            event.update(
                selection=choice,
                readback=readback(choice["frame"], cache),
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
