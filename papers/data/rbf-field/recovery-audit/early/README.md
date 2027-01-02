# Before Q47

[Study index](../../QUESTION-AUDIT.md) · [Restorer](../../../../../tools/rbf-field/restore_early.py) · [Export catalogue](catalogue.json) · [Part digests](PARTS.sha256) · [Five additional archives](ARCHIVES.sha256)

The early studies have descriptive directories. Q18 is [selection](../../selection/), Q28 is [reachability](../../reachability/), Q45 is [verification](../../verification/) and Q46 is [survival](../../survival/). The question index links each earlier study to its own evidence. An export can span several studies, and a question may have no separate ZIP.

## Restore

Use a checkout of this revision. From its root, first [restore the pinned assets](../../SPLIT-ASSETS.md). The remaining commands use local files, Python 3.12 and zlib. The first command verifies all exports in memory. The second writes them into a new directory. Supply basenames after the arguments for a subset.

```bash
python tools/rbf-field/replay_assets.py --check
python tools/rbf-field/restore_early.py
python tools/rbf-field/restore_early.py --output /tmp/ssm-early
```

We compared **103 files, 264,054,345 bytes**, including 50 ZIPs, two gzip checkpoints, 49 JSON files and two CSVs, against the recovered originals. All matched. The collection includes the earlier 108-observation lens study and the original Q14 and Q16 checkpoints. The two gzip files reassemble from their existing verified parts. The Q46 archive uses [its four existing parts](../../survival/inputs/). The five additional ZIPs cover ordered adapters, role symmetry, group actions, Q45 and the independent passive panel. The ordered archive includes one external model and three pairs of adaptation and correction checkpoints. All seven loaded with PyTorch's weights-only reader.

The catalogue restores 97 of the files. It maps each stored member to a checked-in file, pinned asset or unique content in the legacy supplement. The original ZIP headers, ordering and compression settings preserve the exact archives. Three compressed streams that did not regenerate identically are stored verbatim. Recompression can depend on zlib. The final SHA-256 is mandatory. The restorer checks every ZIP and never runs bundled code. Historical instructions, reports, workflow copies and file names describe their respective checkpoints. Use current study guides for the live workflow.
