# Q66b historical correspondence pilot

[Forty published sections](prose.json) from five writers outside the Q66 Lincoln and Austen panels. These are held-out diagnostic documents with model annotations. Neither collection satisfies the [preconditions for confirmation](PLAN.md). The [RAMS](https://nlp.jhu.edu/rams/) annotations around selected triggers do not supply exhaustive Q66 document-level transfers, denials and dates.

## Sources and replay

The five catalog records designate the books as public domain in the USA. The excerpts omit archive wrappers and licensing boilerplate. See [archive reuse](https://www.gutenberg.org/policy/permission.html). James D. Richardson edited the presidential papers. Albert Bigelow Paine edited the letters of Mark Twain (Samuel Clemens).

| Catalog | UTF-8 download | SHA-256 before line-ending conversion |
| --- | --- | --- |
| [Washington](https://www.gutenberg.org/ebooks/11314) | [PG 11314](https://www.gutenberg.org/cache/epub/11314/pg11314.txt) | `fd62bc25e24d74747ea6b23a04c28c49a0e2221883064bea5b36fb4b90ce8df8` |
| [Jefferson](https://www.gutenberg.org/ebooks/10893) | [PG 10893](https://www.gutenberg.org/cache/epub/10893/pg10893.txt) | `4888bb70edb76b50f871f07f3943ab410db6a9d3497005f33df2fa95fa5bd487` |
| [Monroe](https://www.gutenberg.org/ebooks/10919) | [PG 10919](https://www.gutenberg.org/cache/epub/10919/pg10919.txt) | `cda80eadf5b00d949c32e9c5afe3adaf9ec6bc9288f22d413338f02d6a65a3a7` |
| [Harrison](https://www.gutenberg.org/ebooks/13617) | [PG 13617](https://www.gutenberg.org/cache/epub/13617/pg13617.txt) | `9675e475ea974a3e6d3bc252b7bed4cf2931ae0a59af63a0b74f465197244846` |
| [Clemens](https://www.gutenberg.org/ebooks/3199) | [PG 3199](https://www.gutenberg.org/cache/epub/3199/pg3199.txt) | `8a347b0854ad3ffca2da60f7594d4a0f27bed3134514eacca4503e99d4a031f3` |

Decode UTF-8 and normalize line endings to LF. Split the entire download including the wrapper at runs of at least four newlines for the presidents and three for Clemens. IDs encode the archive number and zero-based section index. Keep each section unchanged including headings, typography and line breaks. An edition may have abridged the original. Check the SHA-256 on each UTF-8 section and on the full panel (`876f8438ac0e8fc429b112c98aa4191f8d454d6a04e82858ad1c46afa39c5bb0`).

## Sampling and labeling

The first screen kept sections of 75 to 2,200 characters inclusive. Sort by length then index within each download. The entire sample was selected after inspecting the texts and before reading any predictions.

* **Presidents** — Keep the shortest five per book containing `Senate`, `Congress` or `Representatives` within the first 220 characters. Both houses together are Congress.
* **Clemens** — Keep the shortest ten beginning with `To `, `Letter to `, `Telegram to ` or `Note to ` after leading whitespace. Omit the editorial narration at index 452. Supplement with ten deliberately selected sections featuring enclosures, requests, receipts, additional parties and time cues. The supplement indices are 421, 270, 119, 117, 229, 39, 364, 460, 1282 and 367.

The [Q66 annotation guide](../q66/natural.md) applies. Resolve pseudonyms to Clemens. Use the printed header date where available, expanding abbreviated years from context. A heading anchors a relative day expression. It cannot date a transfer by itself. Keep the day unknown for an unresolved cue and null for absent cues. Predicate offsets are zero-based half-open Unicode character spans. Preserve different item types sharing a predicate and use the head noun for copies. Exclude mere document authorship without evidence of dispatch. Only committed transfers or denials qualify as asserted targets.

Four presidential writers share formulaic language, addressees and an editor. All personal correspondence shares one writer. Length selection favors short texts and the supplement enriches transfer language. The pilot cannot estimate natural prevalence, provide the planned 30 independent clusters per collection, establish human agreement or justify a default change.
