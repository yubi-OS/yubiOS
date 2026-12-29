"""Q65 follow-up. Retain Q56 direction on nine options and isolate clean verbs."""

from q54_decoder import unit
from q56_select import Selector
from q65_reader import Reader, rank


class Guarded(Reader):
    def select(self, row, proposal, vectors):
        result = super().select(row, proposal, vectors)
        if result["reason"] != "field-fusion":
            return dict(result, selector="q65-guarded")
        frames = [o["frame"] for o in proposal["options"]]
        clean = result["proposal_score"] < 0.5
        if len(frames) == 29 and not clean:
            return dict(result, selector="q65-guarded")
        x = unit(row)[0]
        cos = unit(vectors) @ x
        fields = (x - self.center) @ self.fields + self.intercept
        if len(frames) == 9:
            base = Selector.select(self, row, proposal, vectors)
            if clean:
                return dict(
                    base, selector="q65-guarded", reason="retain-q56", verified=False
                )
            # The narrow menu can lack the polarity/verb cell for one sender.
            # Trading away direction to satisfy a verb score is forbidden here.
            ids = [
                j for j, f in enumerate(frames) if f["actor"] == base["frame"]["actor"]
            ]
            reason = "fixed-sender"
        else:
            ids = list(range(len(frames)))
            fields[32:38] = 0
            fields[40:] = 0
            reason = "cosine-verb"
        _, main, cross = self.evidence(row)
        k, details = rank(
            fields,
            main + cross,
            float(x @ self.axis + self.bias),
            [frames[i] for i in ids],
            cos[ids],
        )
        # Expose the original routing signal even when its score was masked.
        details["proposal_score"] = result["proposal_score"]
        i = ids[k]
        return dict(
            selector="q65-guarded",
            route="event",
            reason=reason,
            index=i,
            frame=frames[i],
            caption=proposal["options"][i]["text"],
            cosine=float(cos[i]),
            verified=False,
            **details,
        )
