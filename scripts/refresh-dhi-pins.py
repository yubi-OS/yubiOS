"""Update and stage the Debian index and its two child pins, from the repo root."""

import re
import subprocess
import sys
from pathlib import Path


# The order matches the arguments supplied by fetch-dhi-manifest.yml.
ROWS = ("`dhi.io/debian-base`", "child `linux/amd64`", "child `linux/arm64`")
DIGEST = r"sha256:[0-9a-f]{64}"
CONSUMERS = (
    ":(glob).github/workflows/*.yml",
    ":(glob).github/workflows/*.yaml",
    ":(glob)Containerfile*",
    "scripts/build-local-images.sh",
    "yubiOS-bake.hcl",
)


def refresh(digests):
    if len(digests) != len(ROWS) or not all(re.fullmatch(DIGEST, d) for d in digests):
        raise SystemExit("Expected three sha256 digests for the index, amd64 and arm64")

    pinned = Path("PINNED.md")
    if pinned.is_symlink():
        raise SystemExit("PINNED.md must be a regular file")
    data = pinned.read_bytes().decode()
    updated = data
    replacements = {}
    for label, new in zip(ROWS, digests):
        row = rf"^\| {re.escape(label)}[^|\n]*\| `({DIGEST})`"
        matches = list(re.finditer(row, updated, re.MULTILINE))
        if len(matches) != 1:
            raise SystemExit(f"Expected one pin for {label} in {pinned}")
        match = matches[0]
        replacements[match[1]] = new
        updated = updated[:match.start(1)] + new + updated[match.end(1):]

    changes = {}
    if data != updated:
        changes[pinned] = updated

    # Research corpora and historical evidence embed entire workflow excerpts.
    # Restrict both the files and the references, never replacing a bare hash.
    image = re.compile(
        rf"(?<![\w./-])((?:docker://)?dhi\.io/debian-base(?::trixie-debian13-dev)?@)({DIGEST})\b"
    )
    tracked = subprocess.check_output(["git", "ls-files", "-z", "--", *CONSUMERS])
    for name in tracked.decode().split("\0")[:-1]:
        path = Path(name)
        if path.is_symlink():
            continue
        data = path.read_bytes().decode()
        updated = image.sub(lambda m: m[1] + replacements.get(m[2], m[2]), data)
        if updated != data:
            changes[path] = updated

    for path, content in changes.items():
        path.write_bytes(content.encode())
        print(f"updated {path}")
    if changes:
        subprocess.run(["git", "--literal-pathspecs", "add", "--", *changes], check=True)


if __name__ == "__main__":
    refresh(sys.argv[1:])
