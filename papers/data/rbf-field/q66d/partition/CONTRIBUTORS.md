# OMN-250 · Contributor check after registration

The [plan](PLAN.md) required translation credits. The [original lock](lock.json) captured only bylines. The [supplement](contributors.json) resolves five bylines to eight people and repeats the split checks on a copy. No contributor appears across partitions. All 53 row assignments, 15 stage permissions and 51 query texts in order remain unchanged. The controlled preservation reports still share one generator.

[Van Zile](https://www.gutenberg.org/ebooks/55123), [Mitchell](https://www.gutenberg.org/ebooks/43242) and [Jope-Slade](https://www.gutenberg.org/ebooks/49090) use their catalogued names. [Riou’s translators](https://www.gutenberg.org/ebooks/57287) Cedar Paul and Eden Paul join him in calibration. The [Strang byline](https://www.gutenberg.org/ebooks/39161) covers [George Herbert Ely and Charles James L’Estrange](https://en.wikisource.org/wiki/Portal:Herbert_Strang) in replication.

Run `python tools/rbf-field/partition_panel.py --contributors` from the repository root. The check uses the registered files offline and verifies SHA-256 over canonical JSON. It leaves the labels and decisions alone. Historical training exposure and human adjudication remain separate questions.
