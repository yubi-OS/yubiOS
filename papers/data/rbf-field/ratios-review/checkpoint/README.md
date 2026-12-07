# All-coordinate decoder checkpoint

These 22 numbered files contain one gzip stream in order. Together they preserve the exact new PyTorch checkpoint fitted with 404 public Schema.org reference definitions, a 1,024-coordinate powered input and a 256-token budget. The current checkpoint reads the bound numeric profile published alongside it. The historical Q10 model uses a different frame.

From the repository root, verify and assemble the model, then run the numeric replay.

```sh
data=papers/data/rbf-field/ratios-review
(cd "$data/checkpoint" && sha256sum -c SHA256SUMS) &&
cat "$data"/checkpoint/q14-profile-ambient.pt.gz.[0-9][0-9] > /tmp/q14-profile-ambient.pt.gz &&
echo '9c0609c8dbd1d378e600df6c7dc4e7053bf2558bc889e8f2e541d9bf5180ce27  /tmp/q14-profile-ambient.pt.gz' | sha256sum -c - &&
gzip -dc /tmp/q14-profile-ambient.pt.gz > /tmp/q14-profile-ambient.pt &&
echo 'a9eae0ccc360ffd56e13dd7a31774ddabba3a289b4f107b1fff833a90adfae27  /tmp/q14-profile-ambient.pt' | sha256sum -c - &&
OMP_NUM_THREADS=1 node tools/rbf-field/decode-one.mjs /tmp/q14-profile-ambient.pt --profile < "$data/ambient-profile.json"
```

Compare the direct text with the [recorded replay](../ambient-profile-replay.json). The [source archive and license](../../DECODER-WIDTH.md) identify the underlying data.
