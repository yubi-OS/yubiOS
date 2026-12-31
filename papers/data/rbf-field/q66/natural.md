# Q66 natural prose pilot

[Document records](natural.json) contain 20 official letters, telegrams and messages from Abraham Lincoln and 16 personal letters from Jane Austen. These are two independent historical collections hosted by the same digital archive. This is a purposive sample of published correspondence. It does not estimate transfer prevalence or performance on arbitrary modern prose.

## Provenance and sampling

Both catalog entries identify the works as public domain in the United States. Only the historical edition material is reproduced. We omit the archive's eBook wrapper, logo and license boilerplate. [Archive reuse policy](https://www.gutenberg.org/policy/permission.html).

| Work and raw UTF-8 download | SHA-256 of download, before newline normalization |
| --- | --- |
| [The Papers and Writings of Abraham Lincoln, Volume 6, 1862–1863](https://www.gutenberg.org/ebooks/2658), edited by Arthur Brooks Lapsley, transcription by David Widger · [text](https://www.gutenberg.org/cache/epub/2658/pg2658.txt) | `553834fea8b4d54245c62b8dcc74ff1edeccc6d8e3fe338d7bf3a5cdd0f25769` |
| [The Letters of Jane Austen](https://www.gutenberg.org/ebooks/42078), compiled by Susan Coolidge, transcription by Suzanne Shell, Emmy and the Online Distributed Proofreading Team · [text](https://www.gutenberg.org/cache/epub/42078/pg42078.txt) | `bab2307f14c376144efb1169537d2bb70d47a2c1fd774ef2dc3dfb12e51808b3` |

The curated document file has SHA-256 `8481fb477e59bf232130ae4ce3d626813eb47b0608dad52e1be98e6267b1b9fc`. Sampling used the source texts, lengths and lexical cues before inspecting predictions. Source inspection informed the choice of cues and strata. The file fixes the sample even if the transcriptions later change.

1. Decode UTF-8, normalize CRLF to LF, split the entire download at runs of four or more newlines and enumerate sections from zero, including the wrapper. The numeric suffix of each ID is that index. Preserve every character in the selected section, including line wrapping, headings, punctuation, addresses and printed notes. Each record stores the SHA-256 of its UTF-8 text. The units are complete published sections. They may contain editorial omissions or abridgments in the source edition.
2. Lincoln has 396 eligible sections. Require a literal prefix `MESSAGE TO`, `TO ` or `TELEGRAM TO`, a terminal signature matching `\bA\. LINCOLN\.?$` after trimming and at most 2,000 characters. Take the first four in order, then the first 16 remaining sections matching the following case-insensitive pattern. This enriches the sample for both concrete dispatches and ambiguous uses of the same words.

   ```text
   \b(?:transmit\w*|inclos\w*|enclos\w*|not (?:received|sent)|forwarded|gave (?:him|me|you)|sent (?:you|him|me))\b
   ```

3. Austen has 56 eligible sections. Require index below 83 to exclude the closing reversed-text and supplementary correspondence, a heading matching `^[MDCLXVI]+\.\n` and `DEAR` in the first 180 characters. Sort by increasing length, breaking ties by source order. Take the first 14 and the two shortest above 4,500 characters. The latter two exercise multi-window handling.
4. Transcribe the addressee and writer from the published context. Normalize printed surnames and preserve distinct given names when needed. Record a date only if a complete calendar date is available. Eleven Austen records lack a full date. The heading date anchors relative expressions. It does not by itself date an event.

Both collections are for evaluation only. Repeated names, parties, dispatches and editions make documents dependent. Keep the collections separate and do not describe document-level uncertainty as an author-level estimate. Each collection has one principal author. The limited samples cannot establish generalization to a population of authors.

## Independent annotation guide

Read the whole record, including the addressee, before annotating. Keep the original text available for offsets. Exclude editorial commentary, footnotes and the mere existence of the current letter as evidence of an asserted transfer. A scoreable occurrence requires a transfer predicate, recoverable sender, recipient and object. A header can resolve an explicit pronoun but cannot supply an unstated transfer.

* Include physical goods, money, letters, orders and identifiable messages. Include receipts and enclosures. Exclude troop or person movements, emotions, speech or thoughts without an identifiable transferred item, bare possessions and writing without transmission. Distinguish a transfer from an abstract use of the same verb.
* Use a list per document ID, empty when no occurrence qualifies. Mark the predicate token as a zero-based half-open Unicode character `span` in the unmodified record. Use the first explicit predicate for repeated descriptions of the same fact. Preserve distinct successive transfers and use a separate occurrence for each object type.
* Orient `actor` to sender even for receipt predicates. Use `recipient` for the receiver. First person singular resolves to the author and second person to the addressee. Preserve `we` when plural. Otherwise use the surname, named role or printed collective description. Record source responsibility separately in `owner`, ordinarily the writer, or the attributed speaker for reported speech.
* Use the lowercase lemma in `verb` and a lowercase singular head noun in `item`, including `despatch`, `letter`, `manuscript` for MS. and `dollars` for dollar currency. Resolve an elliptical “yours” to despatch in a telegram, otherwise letter. Use `count` only for explicit numerical quantities, null otherwise.
* Record `negative` as a Boolean. Use `status` of `asserted` for a committed occurrence or denial. Use `reported`, `uncertain`, `request` or `planned` for other mentions. Only asserted facts count as positive extraction targets. Nonassertions serve as controls.
* Record event `day` as YYYY-MM-DD for an anchored date, null with no day cue or `unknown` when the cue cannot be resolved. “Just”, “herewith” and “this morning” resolve to the writing day if available. A date attached to the item, a different clause or a source report does not automatically date its transfer.
* Compare separate annotation passes before system scoring. Preserve the two passes and log adjudication decisions, including residual uncertainty. These passes use model readers with separate contexts. They do not constitute independent human annotation.
