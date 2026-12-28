"""Held-out shipment wording and independent journals for the companion studies.

Each entry describes one shipment with an exact crate count at a single station.
Separate entries may refer to the same shipment. There is no station capacity
limit, and the stated counts are per shipment, never totals across a journal.
The reader receives the lines. The facts are evaluator annotations only.
"""

from functools import lru_cache

NUMBER = {2: "two", 3: "three", 4: "four", 5: "five"}


def render(a, verb, b, qty, sites, slot, style):
    """Render a single mention in one of twelve held-out sentence frames."""
    if not 0 <= slot < 6 or style not in (0, 1) or qty not in NUMBER:
        raise ValueError("unknown template or quantity")
    if len(sites) not in (1, 2, 3) or len(set(sites)) != len(sites) or a == b:
        raise ValueError("expected distinct parties and one to three station options")
    place = sites[0] if len(sites) == 1 else f"either {sites[0]} or {sites[1]}"
    if len(sites) == 3:
        place = f"{sites[0]}, {sites[1]}, or {sites[2]}"
    count = NUMBER[qty] if slot in (0, 3, 4) else str(qty)
    if style == 0:
        return (
            f"At {place}, {a} {verb} a shipment of exactly {count} crates to {b}.",
            f"The consignment {verb} to {b} by {a} at {place} comprised {count} crates in all.",
            f"According to the tally, {a} {verb} exactly {count} crates to {b} at {place}.",
            f"Exactly {count} crates were {verb} by {a} to {b} at {place}, the ledger confirms.",
            f"The load that {a} {verb} to {b} at {place} consisted of exactly {count} crates.",
            f"At {place} a lot of exactly {count} crates was {verb} to {b} by {a}.",
        )[slot]
    return (
        f"The freight register shows that at {place} exactly {count} crates were {verb} to {b} by {a}.",
        f"With {b} as the recipient, {a} {verb} exactly {count} crates at {place}.",
        f"The crates {verb} by {a} to {b} at {place} numbered {count} in all.",
        f"The receipt issued to {b} confirms that {a} {verb} exactly {count} crates at {place}.",
        f"By the yard tally, a shipment of exactly {count} crates was {verb} to {b} by {a} at {place}.",
        f"At {place} the register lists exactly {count} crates that {a} {verb} to {b}.",
    )[slot]


@lru_cache(maxsize=7)
def _words(n):
    """All restricted growth strings, independent of graph or clique enumeration."""
    if n == 0:
        return ((),)
    return tuple(
        (*prefix, k)
        for prefix in _words(n - 1)
        for k in range(max(prefix, default=-1) + 2)
    )


def oracle(facts):
    """All feasible partitions in lexicographic order. Each block needs a common site."""
    if not 0 <= len(facts) <= 6:
        raise ValueError("at most six mentions")
    if any(actor not in (0, 1) or qty <= 0 or not sites for actor, qty, sites in facts):
        raise ValueError("invalid shipment")

    def feasible(labels):
        for group in set(labels):
            entries = [facts[i] for i, k in enumerate(labels) if k == group]
            if len({(a, q) for a, q, _ in entries}) != 1:
                return False
            if not set.intersection(*(set(sites) for _, _, sites in entries)):
                return False
        return True

    return [p for p in _words(len(facts)) if feasible(p)]


def _journal(people, verb, stations, *notes):
    return {
        "people": people.split(),
        "verb": verb,
        "stations": stations.split(),
        "lines": [line for line, *_ in notes],
        "facts": [[a, q, list(sites)] for _, a, q, sites in notes],
    }


def independent():
    """Thirteen separately authored journals, without calling the template renderer."""
    yield _journal(
        "Saskia Eamon",
        "shipped",
        "Fenwick Colby Aldermoor Rosslyn",
        (
            "The waybill for the three crates Saskia shipped to Eamon places the shipment at Fenwick or Colby.",
            0,
            3,
            (0, 1),
        ),
        (
            "Eamon was the recipient when Saskia shipped exactly 3 crates at Colby or Aldermoor.",
            0,
            3,
            (1, 2),
        ),
        (
            "At either Fenwick or Aldermoor, three crates in all were shipped by Saskia to Eamon.",
            0,
            3,
            (0, 2),
        ),
        (
            "The Fenwick ledger lists a load of three crates shipped to Saskia by Eamon.",
            1,
            3,
            (0,),
        ),
    )
    yield _journal(
        "Nicolette Wilfred",
        "dispatched",
        "Porthill Mapleton Brecon Sandwell",
        (
            "Wilfred dispatched a consignment of two crates to Nicolette at Porthill or Mapleton.",
            1,
            2,
            (0, 1),
        ),
        (
            "Two crates were dispatched to Nicolette by Wilfred, at Mapleton or Brecon.",
            1,
            2,
            (1, 2),
        ),
        (
            "The load Wilfred dispatched to Nicolette contained exactly two crates and was logged at Brecon or Sandwell.",
            1,
            2,
            (2, 3),
        ),
        (
            "At Sandwell or Porthill, exactly 2 crates were dispatched by Wilfred to Nicolette.",
            1,
            2,
            (0, 3),
        ),
    )
    yield _journal(
        "Eleni Baxter",
        "mailed",
        "Thistle Keldon Marden Crofton",
        (
            "Baxter mailed four crates to Eleni at Thistle, according to the postal log.",
            1,
            4,
            (0,),
        ),
        (
            "For Eleni, Baxter mailed a batch of four crates at either Thistle or Keldon.",
            1,
            4,
            (0, 1),
        ),
        (
            "The postmark on the 4 crates mailed by Baxter to Eleni reads Keldon.",
            1,
            4,
            (1,),
        ),
        (
            "At Keldon the postal book shows Eleni mailed exactly four crates to Baxter.",
            0,
            4,
            (1,),
        ),
        (
            "Five crates made up the parcel mailed to Eleni by Baxter at Thistle.",
            1,
            5,
            (0,),
        ),
    )
    yield _journal(
        "Romilly Zubin",
        "forwarded",
        "Hadley Whitley Lynton Glenarm",
        ("Romilly forwarded five crates to Zubin at Hadley.", 0, 5, (0,)),
        (
            "The consignment forwarded to Zubin at Hadley or Whitley by Romilly numbered five crates.",
            0,
            5,
            (0, 1),
        ),
        (
            "The five crates Romilly forwarded to Zubin passed through the forwarding desk at Hadley or Lynton.",
            0,
            5,
            (0, 2),
        ),
        (
            "Zubin received a lot of 5 crates forwarded by Romilly at either Hadley or Glenarm.",
            0,
            5,
            (0, 3),
        ),
    )
    yield _journal(
        "Lark Xander",
        "delivered",
        "Branford Kilross Torbay Winslow",
        ("At Kilross, Lark delivered a load of two crates to Xander.", 0, 2, (1,)),
        ("Xander delivered two crates to Lark on the Branford platform.", 1, 2, (0,)),
        ("Lark delivered exactly three crates to Xander at Kilross.", 0, 3, (1,)),
        (
            "The handover at Torbay involved two crates delivered by Lark to Xander.",
            0,
            2,
            (2,),
        ),
        (
            "At Winslow, Lark took delivery of two crates delivered by Xander.",
            1,
            2,
            (3,),
        ),
    )
    yield _journal(
        "Zelda Idris",
        "routed",
        "Marlow Woodvale Bellmere Holtby",
        (
            "The lot routed by Zelda to Idris at Bellmere consisted of four crates.",
            0,
            4,
            (2,),
        ),
        ("Idris routed four crates to Zelda at Marlow or Woodvale.", 1, 4, (0, 1)),
        (
            "Idris signed for 4 crates routed at Bellmere or Holtby by Zelda.",
            0,
            4,
            (2, 3),
        ),
        (
            "The four crates routed to Zelda by Idris were logged at Woodvale.",
            1,
            4,
            (1,),
        ),
    )
    yield _journal(
        "Katia Otis",
        "trucked",
        "Ashbank Deane Longton Rockley",
        (
            "The Ashbank entry records the three crates Otis trucked to Katia.",
            1,
            3,
            (0,),
        ),
        (
            "Three crates, trucked by Otis to Katia, appear in the log for Ashbank or Deane.",
            1,
            3,
            (0, 1),
        ),
        (
            "The manifest confirms that Otis trucked 3 crates to Katia at Deane or Longton.",
            1,
            3,
            (1, 2),
        ),
        (
            "Katia accepted the load of three crates trucked by Otis at Longton or Rockley.",
            1,
            3,
            (2, 3),
        ),
        (
            "At Rockley, the consignment Otis trucked to Katia had three crates.",
            1,
            3,
            (3,),
        ),
    )
    yield _journal(
        "Selma Kenji",
        "ferried",
        "Clifton Dunsby Northam Elwick",
        ("Selma ferried five crates to Kenji at Clifton or Dunsby.", 0, 5, (0, 1)),
        (
            "The pier book shows exactly 5 crates ferried to Kenji by Selma at Dunsby.",
            0,
            5,
            (1,),
        ),
        (
            "At Dunsby or Northam, five crates bound for Kenji were ferried by Selma.",
            0,
            5,
            (1, 2),
        ),
        ("Five crates were ferried to Kenji by Selma on the Northam run.", 0, 5, (2,)),
        (
            "The Northam terminal recorded five crates ferried to Selma by Kenji.",
            1,
            5,
            (2,),
        ),
    )
    yield _journal(
        "Henrik Vivienne",
        "transferred",
        "Blakely Hurst Redvale Irwell",
        (
            "Vivienne transferred a batch of two crates to Henrik at Blakely or Redvale.",
            1,
            2,
            (0, 2),
        ),
        (
            "The batch of 2 crates transferred to Henrik by Vivienne was handled at Hurst or Redvale.",
            1,
            2,
            (1, 2),
        ),
        (
            "At Blakely or Hurst, Vivienne transferred exactly two crates to Henrik.",
            1,
            2,
            (0, 1),
        ),
        (
            "An entry at Redvale confirms that Vivienne transferred two crates to Henrik.",
            1,
            2,
            (2,),
        ),
        (
            "On the Blakely platform, Vivienne transferred four crates to Henrik.",
            1,
            4,
            (0,),
        ),
    )
    yield _journal(
        "Coralie Jonas",
        "transported",
        "Elston Harlowe Brookstead Colwick",
        ("Jonas transported exactly 3 crates to Coralie at Elston.", 1, 3, (0,)),
        (
            "The batch Coralie transported to Jonas at Harlowe contained five crates.",
            0,
            5,
            (1,),
        ),
        (
            "The three crates listed for Coralie were transported by Jonas at Harlowe or Elston.",
            1,
            3,
            (0, 1),
        ),
        (
            "At Harlowe or Brookstead, Coralie transported five crates to Jonas.",
            0,
            5,
            (1, 2),
        ),
        (
            "A shipment of five crates was transported to Jonas by Coralie at Brookstead.",
            0,
            5,
            (2,),
        ),
    )
    yield _journal(
        "Isolde Pavel",
        "returned",
        "Lisburn Arley Farnham Grendon",
        ("Pavel returned four crates to Isolde at Lisburn or Arley.", 1, 4, (0, 1)),
        (
            "Four crates were returned by Pavel to Isolde at Arley or Farnham.",
            1,
            4,
            (1, 2),
        ),
        (
            "At Farnham or Grendon, Isolde took back 4 crates returned by Pavel.",
            1,
            4,
            (2, 3),
        ),
        (
            "The return book lists four crates that Pavel returned to Isolde at Lisburn.",
            1,
            4,
            (0,),
        ),
        ("The Grendon log shows Isolde returned four crates to Pavel.", 0, 4, (3,)),
    )
    yield _journal(
        "Ariadne Lowell",
        "conveyed",
        "Fairburn Harwick Torsby Elmstead",
        (
            "Lowell was the recipient of three crates conveyed by Ariadne at Harwick or Torsby.",
            0,
            3,
            (1, 2),
        ),
        (
            "Ariadne conveyed a consignment of three crates to Lowell at Harwick or Elmstead.",
            0,
            3,
            (1, 3),
        ),
        (
            "The manifest places three crates conveyed by Ariadne to Lowell at Torsby or Elmstead.",
            0,
            3,
            (2, 3),
        ),
        ("At Fairburn, Lowell conveyed exactly three crates to Ariadne.", 1, 3, (0,)),
        (
            "At Fairburn or Torsby, Ariadne conveyed exactly three crates to Lowell.",
            0,
            3,
            (0, 2),
        ),
    )

    yield _journal(
        "Maelle Toby",
        "consigned",
        "Rivington Danby Wellford Harting",
        (
            "The file places the two crates Maelle consigned to Toby at Rivington, Danby, or Wellford.",
            0,
            2,
            (0, 1, 2),
        ),
        (
            "At the Rivington desk, Maelle consigned exactly 2 crates to Toby.",
            0,
            2,
            (0,),
        ),
        ("The Danby ledger shows two crates consigned to Toby by Maelle.", 0, 2, (1,)),
        (
            "Toby was the recipient when Maelle consigned two crates at Wellford.",
            0,
            2,
            (2,),
        ),
    )
