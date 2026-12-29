"""Only an adverse direct role contrast can release a disputed wide veto."""

from q65d_confirm_reader import Reader as Disagreement
from q65d_reader import Reader as Registered


def release(margins):
    centered, direct, _ordered = margins
    return centered + direct < 0.0


class Reader(Disagreement):
    def select(self, row, proposal, vectors):
        base = Registered.select(self, row, proposal, vectors)
        if (
            len(proposal.get("options", ())) == 29
            and base.get("sender_locked")
            and release(base["stock_margins"])
        ):
            base = super().select(row, proposal, vectors)
        return dict(base, selector="q65d-dual")
