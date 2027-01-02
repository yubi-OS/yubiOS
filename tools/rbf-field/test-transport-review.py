"""Optional browser smoke test. Set CHROMIUM to use an installed executable."""

import os
from pathlib import Path
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
    p = b.new_page()
    err = []
    p.on("pageerror", lambda e: err.append(e))
    p.goto(
        (
            Path(__file__).resolve().parents[2]
            / "papers/data/rbf-field/transport/review.html"
        ).as_uri()
    )
    for w in [375, 1250]:
        p.set_viewport_size({"width": w, "height": 880})
        for k in ["new", "prior"]:
            p.select_option("#panel", k)
            for f in ["lost", "wrong", "split", "gain", "all"]:
                p.select_option("#filter", f)
                p.click("#next")
                p.click("#prev")
                if f == "lost":
                    assert p.inner_text("#count") == (
                        "1 / 6" if k == "new" else "0 results"
                    )
                assert p.locator("#bars .row").count() == 8
                assert p.evaluate("document.body.scrollWidth===innerWidth")
        for f in ["loss", "repair", "all"]:
            p.select_option("#kind", f)
            p.click("#after")
            p.click("#before")
            assert "undefined" not in p.inner_text("body")
            assert p.evaluate("document.body.scrollWidth===innerWidth")
        print(w, "OK")
    assert not err, err
    b.close()
