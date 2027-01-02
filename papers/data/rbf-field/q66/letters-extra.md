# Q66 correspondence supplement

This diagnostic panel contains [16 further complete printed sections](letters-extra.json), eight per edition. It uses the same public-domain sources, source hashes, section numbering, preserved text, metadata conventions and independent annotation guide as [the original pilot](natural.md). The original 36 records and labels remain unchanged.

## Selection

Selection used source headers, lexical cues and lengths. The curator inspected no system results. The labels were produced after freezing the documents. The UTF-8 SHA-256 of `letters-extra.json` is `be5c15911f1d1c5b923fa553a4b1c35b92b6852eba2c4ee29e176215c9b7de60`.

1. Apply the original section eligibility tests from [natural.md](natural.md) to the pinned texts. Remove every ID in [natural.json](natural.json). This leaves 376 eligible Lincoln sections and 40 eligible Austen sections.
2. For Lincoln, take all four remaining sections matched by the original enrichment pattern. Among the other sections, 16 contain the literal phrase matched by the case-insensitive expression `\bjust received\b`. Take the first four in source order. Present the eight sections in source order. The receipt stratum creates a contrast between time of receipt and the date attached to the received item.
3. For Austen, use the following case-insensitive cue expression. Sort the 38 matching sections by length and resolve ties in source order. Take the shortest six, then the two shortest above 4,500 characters with a four-digit year matching `\b(?:17|18)\d\d\b` in the first 155 characters. Nine sections meet this latter condition.

   ```text
   \b(?:send(?:ing)?|sent|receive(?:d)?|forward(?:ed)?)\b
   ```

4. Verify that section IDs, UTF-8 text digests, texts and available complete heading dates are unique within the supplement and disjoint from the earlier panel. Five Austen records have only partial heading dates. Preserve internal dates and shifts in the writer's narrative clock. Never use the date of an earlier letter to date its delivery by default.

## Interpretation

The sample deliberately enriches transfer cues. Some cues refer to other events, such as an emotional welcome. The new documents have distinct headings and contexts, although the authors, some addressees, vocabulary and historical circumstances recur. A date match cannot be ruled out where an edition omits part of the heading. Holding documents out of the earlier pilot does not establish independence across authors, unseen subject matter or unrestricted language. Keep this diagnostic separate from the original decision.
