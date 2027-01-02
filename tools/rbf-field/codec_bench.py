"""Compare archived, exact-grid and quantized queries with fixed reference banks."""

from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess, json, lzma
import numpy as np
from integration_data import save, c, chart, kernel, known, get, occupations, unit
from vector_codec import fit, encode, decode, pack, grid, transform


def variants(x, ref, held, labels):
    train = unit(x[ref].astype(float))
    model = fit(train, labels)
    q = grid(train, 16)
    v = transform(q, model["ops"])
    # A positive floor is necessary for singular empirical covariances.
    proxy = 0.5 * np.log2((q.var(0) + 1) / (v.var(0) + 1)).mean()
    y = x[held].copy()
    a = unit(y.astype(float))
    result = {
        "rows": len(y),
        "rawBytes": y.nbytes,
        "rawXZ": len(lzma.compress(y.tobytes(), preset=3)),
        "modelBytes": len(pack(model)),
        "varianceProxy": proxy,
        "runs": {},
    }
    for name, p in [
        ("float", 32),
        ("grid", 32),
        ("task", 1),
        ("task", 32),
        ("task", 128),
    ]:
        payload = encode(y if name == "float" else a, name, model, p)
        z = decode(payload, model)
        if name == "float":
            assert z.tobytes() == y.tobytes()
        if name == "grid":
            np.testing.assert_array_equal(z * 65536, grid(a, 16))
        info = {
            "bytes": len(payload),
            "cos": float((unit(z.astype(float)) * a).sum(1).mean()),
            "maxLogitBound": float(
                p * np.linalg.norm(unit(z.astype(float)) - a, axis=1).max()
            ),
        }
        result["runs"][name + str(p) if name == "task" else name] = info
        yield result, info, z


def run():
    rows, x, ref, h = c.bank()
    paths = get("live-schema-readout.json")["readout"]["paths"]
    baseline = None
    for schema, info, z in variants(x, ref, h, [rows[i]["family"] for i in ref]):
        v = x.astype(float)
        v[h] = z
        audit = []
        info["q6"] = known(kernel(chart(unit(v), ref), ref), paths, ref, h, audit)
        if baseline is None:
            baseline = audit
        info["q6Changed"] = sum(
            a[0] != b[0] for a, b in zip(baseline, audit, strict=True)
        )
        info["q6Lost"] = sum(
            a[1] and not b[1] for a, b in zip(baseline, audit, strict=True)
        )
        info["q6Fixed"] = sum(
            not a[1] and b[1] for a, b in zip(baseline, audit, strict=True)
        )
    result = {"schema": schema}
    for rev in [False, True]:
        x, codes, _, ref, h = occupations(rev)
        split = "reverse" if rev else "original"
        with TemporaryDirectory() as folder:
            files = []
            for part, info, z in variants(x, ref, h, [codes[i][:2] for i in ref]):
                path = Path(folder) / str(len(files))
                z.astype("<f4").tofile(path)
                files.append(path)
            scores = json.loads(
                subprocess.check_output(
                    ["node", Path(__file__).with_name("codec-gates.mjs"), split, *files]
                )
            )
            for item, score in zip(part["runs"].values(), scores, strict=True):
                item.update(score)
            result[split] = part
    save("codec.json", result)


if __name__ == "__main__":
    run()
