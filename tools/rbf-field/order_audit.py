"""Validate signed role contrasts in native CLS space. No model or labels are fitted."""
import argparse
import json
from pathlib import Path
from zipfile import ZipFile
import numpy as np
from order_data import OUT, PANELS, VERBS, payload, sha
from q48_data import TEST, block

FACTORS = ('opening', 'voice', 'mention')
PLAN = json.loads((OUT/'protocol.json').read_text())


def unit(raw, n):
    a = np.frombuffer(raw, '<f4').astype(np.float64).reshape(n, 1024)
    length = np.linalg.norm(a, axis=1, keepdims=True)
    if not np.isfinite(length).all() or np.any(length == 0):
        raise ValueError('invalid CLS row')
    return a / length


def contrast(x, factor):
    """Input axes are event, reversal, opening, passive, actor last, coordinate."""
    if x.shape[1:5] != (2, 2, 2, 2):
        raise ValueError('incomplete factorial')
    # For each comparison, group the four rows by factor level and semantic role.
    quad = np.moveaxis(x, (2+FACTORS.index(factor), 1), (-3, -2))
    a, b, c, d = quad.reshape(-1, 4, x.shape[-1]).transpose(1, 0, 2)
    f, l = a-b, c-d
    dot = lambda u, v: np.einsum('ij,ij->i', u, v)
    norm = np.sqrt(dot(f, f)*dot(l, l))
    if not np.isfinite(norm).all() or (norm == 0).any():
        raise ValueError('undefined contrast')
    prod = dot(f, l)
    cosine = prod / norm
    odd = dot(f-l, f-l)/4
    even = dot(f+l, f+l)/4
    # Check against a second calculation using only distances between original rows.
    dist = lambda u, v: np.linalg.norm(u-v, axis=1)**2
    cross = (dist(a, d)+dist(b, c)-dist(a, c)-dist(b, d))/2
    total = (dist(a, b)+dist(c, d))/2
    np.testing.assert_allclose(prod, cross, atol=1e-12, rtol=0)
    np.testing.assert_allclose(odd, (total-cross)/2, atol=1e-12, rtol=0)
    np.testing.assert_allclose(odd+even, total, atol=1e-12, rtol=0)
    if (np.abs(prod) > 1e-12).all():
        np.testing.assert_array_equal(prod < 0, cross < 0)
    return np.array([len(prod), (prod < 0).sum(), (prod == 0).sum(), odd.sum(),
                     even.sum(), cosine.sum(), (cosine**2).sum(), np.abs(prod).min()])


def rates(s):
    return np.stack((s[..., 1]/s[..., 0], s[..., 3]/(s[..., 3]+s[..., 4])), -1)


def summarize(s):
    n, k, ties, odd, even, cos, axis, _ = s.sum(0)
    return dict(n=int(n), negative=int(k), zero=int(ties), negativeRate=k/n,
                oddShare=odd/(odd+even), meanCos=cos/n, meanCosSquared=axis/n,
                negativeMeanBlocks=int((s[:, 5] < 0).sum()),
                majorityOddBlocks=int((s[:, 3] > s[:, 4]).sum()), minAbsDot=s[:, 7].min())


def interval(dist):
    return np.quantile(dist, [.0125, .9875], axis=0).T.tolist()


def analyze(blocks):
    # Resample the same whole verbs for both panels. Recompute ratios of totals.
    assert blocks.shape == (36, 2, 3, 8)
    draws = np.random.default_rng(480726).integers(0, 36, (20000, 36))
    result = {}
    boot = []
    for p, name in enumerate(PANELS):
        result[name] = {f: summarize(blocks[:, p, j]) for j, f in enumerate(FACTORS)}
        boot.append(rates(blocks[:, p, 2][draws].sum(1)))
        result[name]['mention']['intervals'] = interval(boot[-1])
    result['transferMinusRelative'] = dict(
        difference=np.diff(rates(blocks[:, :, 2].sum(0)), axis=0)[0].tolist(),
        intervals=interval(boot[1]-boot[0]))
    return result


def history(root):
    hashes = json.loads((OUT.parent/'q48/plan.json').read_text())['inputs']
    runs = []
    for i in TEST:
        raw = (root/f'{i}.f32').read_bytes()
        if sha(raw) != hashes[str(i)]:
            raise ValueError('Q48 input drift')
        x = unit(raw, 196)[72:168].reshape(6, 2, 2, 2, 2, 1024)[block(i)[3]]
        runs.append([contrast(x, f) for f in FACTORS])
    result = {f: summarize(np.array(runs)[:, j]) for j, f in enumerate(FACTORS)}
    assert result['mention']['negative'] == 690
    np.testing.assert_allclose(result['mention']['oddShare'], .7314387913501678, atol=1e-12, rtol=0)
    return result


def audit(path):
    runs, manifest = [], []
    with ZipFile(path) as z:
        if sorted(z.namelist()) != sorted(f'{i}.{suffix}' for i in range(36)
                                         for suffix in ('json', 'f32')):
            raise ValueError('unexpected archive members')
        for i, verb in enumerate(VERBS):
            texts = z.read(f'{i}.json')
            if texts != payload(i):
                raise ValueError('wrong row order')
            raw = z.read(f'{i}.f32')
            x = unit(raw, 160).reshape(PLAN['shape'][1:])
            runs.append([[contrast(panel, f) for f in FACTORS] for panel in x])
            manifest.append(dict(verb=verb, texts=sha(texts), vectors=sha(raw)))
    return np.array(runs), manifest


def save_or_compare(path, obj, write):
    if write:
        path.write_text(json.dumps(obj, indent=2, allow_nan=False)+'\n')
    else:
        def compare(a, b):
            if isinstance(a, dict):
                assert a.keys() == b.keys()
                for key in a:
                    compare(a[key], b[key])
            elif isinstance(a, list):
                for x, y in zip(a, b, strict=True):
                    compare(x, y)
            elif isinstance(a, float):
                np.testing.assert_allclose(a, b, atol=1e-11, rtol=0)
            else:
                assert a == b
        compare(obj, json.loads(path.read_text()))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('archive', type=Path)
    parser.add_argument('--history', type=Path, help='optional extracted Q48 directory')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    runs, hashes = audit(args.archive)
    result = analyze(runs)
    record = dict(inputs=hashes, panels=PANELS, factors=FACTORS,
                  fields='n negative zero odd even sumCos sumCosSquared minAbsDot'.split(),
                  rows=runs.tolist())
    # Make the metadata JSON-native for replay.
    save_or_compare(OUT/'blocks.json', json.loads(json.dumps(record)), args.write)
    save_or_compare(OUT/'results.json', result, args.write)
    if args.history:
        save_or_compare(OUT/'historical.json', history(args.history), args.write)
    print(json.dumps(result, indent=2))
