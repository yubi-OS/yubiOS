#!/usr/bin/env python3
# SPDX-License-Identifier: LGPL-2.1-or-later
"""verify-beta-gates.py: deterministic Beta release-gate verifier (OMN-215).

Every verdict is computed from repository files (Markdown tables, YAML workflows,
TOML kargs, mkosi.conf, Containerfile instructions, Rego rules, patch bytes, file
modes) and, in release mode, from live registry and GitHub API responses. There
is no fixture table and no pre-written PASS string.

Offline gates (always run; `--offline` names this set explicitly):
  G1  base-image-lockstep   PINNED.md fedora-bootc digest == every Containerfile* FROM, the
                            FEDORA_BOOTC_IMAGE env of ci_mkosi-installer.yml and
                            ci_fork_gnome-control-center.yml, and every fedora-bootc digest in
                            workflow YAML (quay.io or the build-cache mirror form)
  G2  dhi-lockstep          every dhi.io/debian-base@ value in workflow YAML == PINNED.md
  G3  actions-pinned        every `uses: owner/repo@sha` in workflow YAML is in PINNED.md
  G4  antimony-lockstep     Containerfile Antimony sha256/sha512 per arch == PINNED.md rows
  G5  adr-sequence          docs/ADR.md ADR-001..ADR-N contiguous, unique, ADR-035..037 present
  G6  ci-groups-resolve     every workflow named in ci.yml WORKFLOWS=(...) exists
  G7  beta-docs             docs/BETA.md, docs/INSTALL.md, docs/THREAT_MODEL.md structure
  G8  gate-status           docs/BETA.md `## Gate Status` covers every Ranked Roadmap issue
  G9  kargs-audit           audit=1 (and no audit=0) in kargs.d TOML, install TOML, mkosi.conf
  G10 image-key-strip       Containerfile removes *.key from /usr/lib/yubiOS/secureboot and asserts it
  G11 syft-scanner-pin      yubiOS.rego admits buildkit-syft-scanner only by the PINNED.md digest
  G12 uboot-patch-pins      every firmware/u-boot patch sha256 in ci_firmware-rk.yml matches the
                            file; the 0003 RK3399 SDHCI patch is pinned
  G13 owner-scripts         backup, lockdown, upgrade and usr-txn scripts present, executable,
                            and `bash -n` clean

Release gates (`--release-tag TAG`; online unless `--no-network`):
  R1  release-docs          TECHNICAL_PREVIEW.md mentions TAG
  R2  release-gate-status   no P0/P1 Gate Status row is anything but Closed
  R3  release-registers     no active Beta P0/P1 tasks or blockers
  O1  base-digest-alive     PINNED fedora-bootc digest resolves on quay.io or the mirror
  O2  syft-digest-alive     PINNED buildkit-syft-scanner digest resolves on Docker Hub
  O3  antimony-assets       chromium-provenance release asset digests == PINNED.md
  O4  ci-evidence           Cut Rule workflows green at --sha; Closed evidence runs green, PRs merged

Only the independent --finalize-run + --installer-run invocation adds O5 and
can produce release_verified=true. A passing preflight cannot authorize a cut.

Exit: 0 every selected gate passes, 1 any gate fails, 2 usage error.
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover - Python < 3.11
    tomllib = None
try:
    import yaml
except ModuleNotFoundError:
    yaml = None

HEX64 = r"[0-9a-f]{64}"
HEX128 = r"[0-9a-f]{128}"
STATUSES = ("Open", "Code Shipped (Hardware Proof Pending)", "Closed")
OWNER_SCRIPTS = (
    "usr/lib/yubiOS/enroll-backup.sh",
    "usr/lib/yubiOS/verify-sb-lockdown.sh",
    "usr/lib/yubiOS/yubios-upgrade.sh",
    "usr/lib/yubiOS/usr-txn.sh",
)
# Keep in step with mirrored_consumers in .github/workflows/fetch-fedora-bootc-manifest.yml.
MIRRORED_CONSUMERS = ("ci_mkosi-installer.yml", "ci_fork_gnome-control-center.yml", "ci_test_uki-composefs-matrix.yml")
KARGS_FILES = ("usr/lib/bootc/kargs.d/50-yubiOS.toml", "usr/lib/bootc/install/50-yubiOS.toml", "mkosi.conf")
REQUIRED_ADRS = (35, 36, 37)
REPOSITORY = "yubi-OS/yubiOS"
API = f"https://api.github.com/repos/{REPOSITORY}"
CUT_WORKFLOWS = {"yubiOS-ci.yml", "ci_dev_image.yml", "ci_firmware-rk.yml",
                 "ci_mkosi-installer.yml", "ci_test_bootc-filesystem.yml"}
INPUT_GLOBS = (
    "PINNED.md", "README.md", "TECHNICAL_PREVIEW.md", "Containerfile*", "yubiOS.rego", "yubiOS-bake.hcl",
    "mkosi.conf", "usr/lib/bootc/kargs.d/*.toml", "usr/lib/bootc/install/*.toml",
    "docs/TODO.md", "docs/BLOCKERS.md", "docs/ADR.md", "docs/BETA.md", "docs/INSTALL.md", "docs/THREAT_MODEL.md", "docs/TECHNICAL_PREVIEW.md",
    ".github/workflows/*.yml", "firmware/u-boot/*.patch", "scripts/build-board-sd-image.sh",
    "scripts/flash-device-e2e.sh", "scripts/verify-beta-gates.py",
) + OWNER_SCRIPTS


class Gate:
    def __init__(self, gid: str, name: str):
        self.gid, self.name, self.errors, self.facts = gid, name, [], {}

    def fail(self, msg: str) -> None:
        self.errors.append(msg)

    @property
    def ok(self) -> bool:
        return not self.errors

    def as_dict(self) -> dict:
        return {"id": self.gid, "name": self.name, "ok": self.ok, "errors": self.errors, "facts": self.facts}


def read(root: Path, rel: str) -> str:
    p = root / rel
    return p.read_text(encoding="utf-8") if p.is_file() else ""


def workflow_files(root: Path) -> list[Path]:
    return sorted((root / ".github/workflows").glob("*.yml"))


def load_yaml(path: Path):
    if yaml is None:
        raise SystemExit("verify-beta-gates.py needs PyYAML (Debian: python3-yaml)")
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def walk(node, key=None):
    """Yield (key, value) for every scalar in a parsed YAML tree."""
    if isinstance(node, dict):
        for k, v in node.items():
            yield from walk(v, k)
    elif isinstance(node, list):
        for v in node:
            yield from walk(v, key)
    else:
        yield key, node


def iter_steps(doc: dict):
    for jname, job in (doc.get("jobs") or {}).items():
        if not isinstance(job, dict):
            continue
        for step in job.get("steps") or []:
            if isinstance(step, dict):
                yield jname, job, step


def md_section(text: str, heading: str) -> str:
    """Body of the first `## heading` section (up to the next `## `)."""
    m = re.search(rf"^##\s+{re.escape(heading)}\s*$", text, re.M)
    if not m:
        return ""
    nxt = re.search(r"^##\s", text[m.end():], re.M)
    return text[m.end(): m.end() + nxt.start()] if nxt else text[m.end():]


def md_table_rows(text: str) -> list[list[str]]:
    rows = []
    for line in text.splitlines():
        s = line.strip()
        if not (s.startswith("|") and s.endswith("|")):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if all(re.fullmatch(r":?-{3,}:?", c) for c in cells if c):
            continue
        rows.append(cells)
    return rows


def pinned_table(root: Path, section: str) -> list[list[str]]:
    rows = md_table_rows(md_section(read(root, "PINNED.md"), section))
    return rows[1:] if rows else []


def first_digest(cell: str) -> str | None:
    m = re.search(rf"sha256:({HEX64})", cell)
    return f"sha256:{m.group(1)}" if m else None


def pinned_image_digest(root: Path, image: str) -> str | None:
    for row in pinned_table(root, "Container Images"):
        if row and re.match(rf"`{re.escape(image)}(?::[\w.-]+)?`", row[0]):
            return first_digest(row[1]) if len(row) > 1 else None
    return None


# ---------------------------------------------------------------- offline gates

def g1_base(root: Path) -> Gate:
    g = Gate("G1", "base-image-lockstep")
    quay = pinned_image_digest(root, "quay.io/fedora/fedora-bootc")
    mirror = pinned_image_digest(root, "docker.io/0mniteck/build-cache")
    if not quay:
        g.fail("PINNED.md Container Images has no quay.io/fedora/fedora-bootc digest row")
        return g
    if mirror and mirror != quay:
        g.fail(f"PINNED.md build-cache mirror row {mirror} != quay.io row {quay}")
    accepted = {f"quay.io/fedora/fedora-bootc@{quay}", f"docker.io/0mniteck/build-cache@{quay}"}
    g.facts.update(pinned=quay, mirror_row=mirror)
    froms = 0
    for cf in sorted(root.glob("Containerfile*")):
        for n, line in enumerate(cf.read_text(encoding="utf-8").splitlines(), 1):
            s = line.strip()
            if s.upper().startswith("FROM ") and ("fedora-bootc" in s or "0mniteck/build-cache" in s):
                froms += 1
                if s.split()[1] not in accepted:
                    g.fail(f"{cf.name}:{n} FROM {s.split()[1]} is not the PINNED.md digest {quay}")
    if not froms:
        g.fail("no fedora-bootc FROM in any top-level Containerfile*")
    for name in MIRRORED_CONSUMERS:
        wf = root / ".github/workflows" / name
        if not wf.is_file():
            g.fail(f"missing .github/workflows/{name}")
            continue
        vals = [v for k, v in walk(load_yaml(wf)) if k == "FEDORA_BOOTC_IMAGE"]
        if not vals:
            g.fail(f"{name}: no FEDORA_BOOTC_IMAGE env")
        for v in vals:
            if str(v).strip() not in accepted:
                g.fail(f"{name}: FEDORA_BOOTC_IMAGE {v} is not the PINNED.md digest {quay}")
    refs = 0
    for wf in workflow_files(root):
        for _, v in walk(load_yaml(wf)):
            for m in re.finditer(rf"(?:quay\.io/fedora/fedora-bootc|docker\.io/0mniteck/build-cache)(?::[\w.-]+)?@(sha256:{HEX64})", str(v)):
                refs += 1
                if m.group(1) != quay:
                    g.fail(f"{wf.name}: fedora-bootc digest {m.group(1)[:19]}... != PINNED {quay[:19]}...")
    g.facts.update(froms_checked=froms, workflow_refs_checked=refs)
    return g


def g2_dhi(root: Path) -> Gate:
    g = Gate("G2", "dhi-lockstep")
    want = pinned_image_digest(root, "dhi.io/debian-base")
    if not want:
        g.fail("PINNED.md has no dhi.io/debian-base index digest row")
        return g
    n = 0
    for wf in workflow_files(root):
        for _, v in walk(load_yaml(wf)):
            for m in re.finditer(rf"dhi\.io/debian-base(?::[\w.-]+)?@(sha256:{HEX64})", str(v)):
                n += 1
                if m.group(1) != want:
                    g.fail(f"{wf.name}: dhi.io/debian-base@{m.group(1)[:19]}... != PINNED {want[:19]}...")
    g.facts.update(pinned=want, refs_checked=n)
    return g


def g3_actions(root: Path) -> Gate:
    g = Gate("G3", "actions-pinned")
    allowed = set()
    for row in pinned_table(root, "GitHub Actions"):
        if len(row) >= 2:
            m1, m2 = re.match(r"`([\w.-]+/[\w.-]+)`", row[0]), re.match(r"`([0-9a-f]{40})`", row[1])
            if m1 and m2:
                allowed.add((m1.group(1), m2.group(1)))
    if not allowed:
        g.fail("PINNED.md GitHub Actions table is empty or unparsable")
    n = 0
    for wf in workflow_files(root):
        for k, v in walk(load_yaml(wf)):
            if k != "uses" or not isinstance(v, str) or v.startswith("./") or v.startswith("0mniteck/.pki"):
                continue
            m = re.match(r"([\w.-]+/[\w.-]+)(?:/[\w./-]+)?@(\S+)$", v.strip())
            if not m:
                g.fail(f"{wf.name}: unparsable uses: {v}")
                continue
            n += 1
            if (m.group(1), m.group(2)) not in allowed:
                g.fail(f"{wf.name}: uses {m.group(1)}@{m.group(2)} not pinned in PINNED.md")
    g.facts["uses_checked"] = n
    return g


def g4_antimony(root: Path) -> Gate:
    g = Gate("G4", "antimony-lockstep")
    cf = read(root, "Containerfile")
    tag = re.search(r"chromium-provenance/releases/download/(antimony-v[\w.-]+)/", cf)
    if not tag:
        g.fail("Containerfile has no chromium-provenance Antimony download URL")
        return g
    g.facts["tag"] = tag.group(1)
    rows = pinned_table(root, "yubi-OS Release Binaries")
    for arch in ("aarch64", "x86_64"):
        blk = re.search(rf"{arch}\)\s*\\\s*\n(.*?);;", cf, re.S)
        s256 = re.search(rf'ant_sha256="({HEX64})"', blk.group(1)) if blk else None
        s512 = re.search(rf'ant_sha512="({HEX128})"', blk.group(1)) if blk else None
        row = next((r for r in rows if len(r) >= 6 and tag.group(1) in r[0] and r[2].rstrip("`").endswith(f".{arch}.rpm")), None)
        if not (s256 and s512 and row):
            g.fail(f"{arch}: missing Containerfile checksum or PINNED.md row for {tag.group(1)}")
            continue
        p256, p512 = re.search(HEX64, row[4]), re.search(HEX128, row[5])
        if not (p256 and p512) or (s256.group(1), s512.group(1)) != (p256.group(0), p512.group(0)):
            g.fail(f"{arch}: Containerfile Antimony checksums differ from PINNED.md")
        g.facts[f"{arch}_sha256"] = s256.group(1)
    return g


def g5_adr(root: Path) -> Gate:
    g = Gate("G5", "adr-sequence")
    nums = [int(x) for x in re.findall(r"^##\s+ADR-(\d+)\b", read(root, "docs/ADR.md"), re.M)]
    if not nums:
        g.fail("docs/ADR.md has no '## ADR-NNN' headings")
        return g
    dups = sorted({n for n in nums if nums.count(n) > 1})
    missing = sorted(set(range(1, max(nums) + 1)) - set(nums))
    if dups:
        g.fail(f"duplicate ADR numbers: {dups}")
    if missing:
        g.fail(f"ADR numbering gaps: {missing}")
    for n in REQUIRED_ADRS:
        if n not in nums:
            g.fail(f"docs/ADR.md lacks ADR-{n:03d}")
    g.facts.update(highest=max(nums), next=max(nums) + 1, count=len(nums))
    return g


def g6_groups(root: Path) -> Gate:
    g = Gate("G6", "ci-groups-resolve")
    ci = root / ".github/workflows/ci.yml"
    names = set()
    if ci.is_file():
        for _, v in walk(load_yaml(ci)):
            for m in re.finditer(r"WORKFLOWS=\(([^)]*)\)", str(v)):
                names.update(m.group(1).split())
    if not names:
        g.fail("ci.yml declares no WORKFLOWS=(...) groups")
    for n in sorted(names):
        if not (root / ".github/workflows" / n).is_file():
            g.fail(f"ci.yml group references missing workflow {n}")
    g.facts["workflows_in_groups"] = len(names)
    return g


def g7_docs(root: Path) -> Gate:
    g = Gate("G7", "beta-docs")
    for rel in ("docs/BETA.md", "docs/INSTALL.md", "docs/THREAT_MODEL.md"):
        text = read(root, rel)
        if not text:
            g.fail(f"missing {rel}")
            continue
        heads = re.findall(r"^## (.+?)\s*$", text, re.M)
        dup = sorted({h for h in heads if heads.count(h) > 1})
        if dup:
            g.fail(f"{rel}: duplicate '## ' headings {dup}")
        if "\u2014" in text and rel == "docs/INSTALL.md":
            g.fail("docs/INSTALL.md contains an em dash")
    if not re.search(r"^##\s+.*Beta", read(root, "docs/THREAT_MODEL.md"), re.M):
        g.fail("docs/THREAT_MODEL.md has no '## ... Beta ...' delta section")
    install = read(root, "docs/INSTALL.md")
    for token in ("scripts/build-board-sd-image.sh", "yubiOS-enroll-backup", "yubiOS-upgrade", "yubiOS-usr-txn",
                  "cosign verify-blob", "owner-setup-mode"):
        if install and token not in install:
            g.fail(f"docs/INSTALL.md does not document {token}")
    for rel in re.findall(r"\]\((?!https?:|#)([^)#\s]+)", install):
        target = (root / "docs" / rel).resolve()
        if not target.exists():
            g.fail(f"docs/INSTALL.md links to missing {rel}")
    return g


def roadmap_tiers(beta: str) -> dict[str, str]:
    tiers = {}
    body = md_section(beta, "Ranked Roadmap (P0 to P3)")
    for row in md_table_rows(body):
        m = re.fullmatch(r"(P[0-3])-\d+", row[0]) if row else None
        if not m or len(row) < 2:
            continue
        for issue in re.findall(r"OMN-\d+", row[1]):
            tiers.setdefault(issue, m.group(1))
    return tiers


def resolve_evidence(root: Path, cell: str) -> tuple[list[str], list[str], list[str], list[str]]:
    """Return (paths_ok, paths_missing, run_ids, pr_numbers) cited in an evidence cell."""
    ok, missing = [], []
    for ref in re.findall(r"`([\w.*/-]+/[\w.*/-]+|[\w.-]+\.(?:md|sh|py|yml|toml|rego|hcl|patch))`", cell):
        if "*" in ref:
            (ok if glob.glob(str(root / ref)) else missing).append(ref)
        else:
            (ok if (root / ref).exists() else missing).append(ref)
    runs = re.findall(r"\brun\s+`?(\d{9,12})`?", cell)
    prs = re.findall(r"\bPR\s*#(\d+)", cell)
    return ok, missing, runs, prs


def g8_gate_status(root: Path) -> Gate:
    g = Gate("G8", "gate-status")
    beta = read(root, "docs/BETA.md")
    tiers = roadmap_tiers(beta)
    if not tiers:
        g.fail("docs/BETA.md Ranked Roadmap lists no OMN issues")
        return g
    rows = md_table_rows(md_section(beta, "Gate Status"))
    if not rows:
        g.fail("docs/BETA.md has no '## Gate Status' table")
        return g
    header = [c.lower() for c in rows[0]]
    want_header = ["issue", "tier", "status", "code and ci evidence", "remaining proof"]
    if header != want_header:
        g.fail(f"Gate Status header {rows[0]} != {want_header}")
        return g
    seen, evidence, by_status = {}, [], {s: [] for s in STATUSES}
    for row in rows[1:]:
        if len(row) != 5:
            g.fail(f"Gate Status row has {len(row)} cells: {row}")
            continue
        issues = re.findall(r"OMN-\d+", row[0])
        if not issues:
            g.fail(f"Gate Status row names no issue: {row[0]}")
            continue
        tier, status = row[1], row[2]
        if status not in STATUSES:
            g.fail(f"{issues[0]}: status '{status}' not in {list(STATUSES)}")
        ok, missing, runs, prs = resolve_evidence(root, row[3])
        for issue in issues:
            if issue in seen:
                g.fail(f"{issue}: duplicate Gate Status row")
            seen[issue] = (tier, status)
            if issue == "OMN-215" and status == "Closed":
                if not runs:
                    g.fail("OMN-215: Closed needs a prior main rehearsal run")
                g.facts["rehearsal_runs"] = runs
            if issue in tiers and tiers[issue] != tier:
                g.fail(f"{issue}: Gate Status tier {tier} != Ranked Roadmap tier {tiers[issue]}")
            if status in by_status:
                by_status[status].append(issue)
        for ref in missing:
            g.fail(f"{issues[0]}: evidence path {ref} does not exist")
        if status != "Open" and not (ok or runs or prs):
            g.fail(f"{issues[0]}: {status} without evidence (repo path, 'run <id>' or 'PR #n')")
        if status != "Closed" and not row[4]:
            g.fail(f"{issues[0]}: {status} row must name the remaining proof")
        evidence += [("run", r) for r in runs] + [("pr", n) for n in prs if status == "Closed"]
    for issue in sorted(tiers, key=lambda s: int(s.split("-")[1])):
        if issue not in seen:
            g.fail(f"{issue}: Ranked Roadmap issue has no Gate Status row")
    g.facts.update(tiers=tiers, status={k: sorted(v) for k, v in by_status.items()}, evidence_refs=evidence)
    return g


def mkosi_cmdline(text: str) -> list[str]:
    out, active = [], False
    for line in text.splitlines():
        if re.match(r"^KernelCommandLine\s*=", line):
            active = True
            out += line.split("=", 1)[1].split()
            continue
        if active:
            if line[:1].isspace() and line.strip() and not line.strip().startswith("#"):
                out += line.split()
            elif line.strip() and not line[:1].isspace():
                active = False
    return out


def toml_kargs(doc: dict) -> list[str]:
    """`kargs` at the top level (kargs.d) or inside a table such as `[install]`."""
    out = list(doc.get("kargs") or [])
    for v in doc.values():
        if isinstance(v, dict):
            out += toml_kargs(v)
    return [str(k) for k in out]


def g9_kargs(root: Path) -> Gate:
    g = Gate("G9", "kargs-audit")
    for rel in KARGS_FILES:
        text = read(root, rel)
        if not text:
            g.fail(f"missing {rel}")
            continue
        if rel.endswith(".toml"):
            if tomllib is None:
                g.fail("python3 tomllib unavailable")
                continue
            kargs = toml_kargs(tomllib.loads(text))
        else:
            kargs = mkosi_cmdline(text)
        g.facts[rel] = [k for k in kargs if k.startswith("audit")]
        if "audit=1" not in kargs:
            g.fail(f"{rel}: kernel command line lacks audit=1")
        if "audit=0" in kargs:
            g.fail(f"{rel}: kernel command line still carries audit=0")
    return g


def dockerfile_instructions(text: str) -> list[tuple[int, str, str]]:
    """(line, KEYWORD, args) with backslash continuations and heredoc bodies joined, comments dropped."""
    out: list[tuple[int, str, str]] = []
    buf, start, heredoc = "", 0, None

    def emit() -> None:
        parts = buf.split(None, 1)
        out.append((start, parts[0].upper(), parts[1] if len(parts) > 1 else ""))

    for n, line in enumerate(text.splitlines(), 1):
        if heredoc:
            buf += "\n" + line
            if line.strip() == heredoc:
                heredoc = None
                emit()
                buf = ""
            continue
        if not buf and (not line.strip() or line.lstrip().startswith("#")):
            continue
        if buf and line.lstrip().startswith("#"):
            continue
        if not buf:
            start = n
        if line.rstrip().endswith("\\"):
            buf += line.rstrip()[:-1] + " "
            continue
        buf += line
        h = re.search(r"<<-?['\"]?([A-Z_]+)['\"]?\s*$", buf)
        if h:
            heredoc = h.group(1)
            continue
        emit()
        buf = ""
    return out


def g10_key_strip(root: Path) -> Gate:
    g = Gate("G10", "image-key-strip")
    text = read(root, "Containerfile")
    if not text:
        g.fail("missing Containerfile")
        return g
    ins = dockerfile_instructions(text)
    stage_start = next((i for i, (_, k, a) in enumerate(ins) if k == "FROM" and ("fedora-bootc" in a or "0mniteck/build-cache" in a)), None)
    if stage_start is None:
        g.fail("Containerfile has no fedora-bootc base stage")
        return g
    # Split into stages: (alias, parent, instructions). The strip may live in the base stage
    # itself or in a later stage derived from it (e.g. `FROM rootfs_prep AS rootfs_sealed`),
    # as long as the exported `rootfs` stage copies its tree from that stage or a descendant.
    starts = [i for i, (_, k, _a) in enumerate(ins) if k == "FROM"]
    stages = []
    for si, s in enumerate(starts):
        e = starts[si + 1] if si + 1 < len(starts) else len(ins)
        words = ins[s][2].split()
        words = [w for w in words if not w.startswith("--")]
        parent = words[0] if words else ""
        alias = words[2] if len(words) >= 3 and words[1].upper() == "AS" else ""
        stages.append((alias, parent, ins[s + 1:e], s))
    base_idx = next(i for i, st in enumerate(stages) if st[3] == stage_start)
    chain = [base_idx]
    for i in range(base_idx + 1, len(stages)):
        if stages[i][1] and stages[i][1] in {stages[c][0] for c in chain if stages[c][0]}:
            chain.append(i)
    base_body = stages[base_idx][2]
    last_copy = max((i for i, (_, k, a) in enumerate(base_body) if k == "COPY" and re.match(r"(--\S+\s+)*usr/\s+/usr/", a)), default=None)
    if last_copy is None:
        g.fail("base stage has no `COPY usr/ /usr/`")
        return g
    rm_re = re.compile(r"\brm\b[^;&|]*/usr/lib/yubiOS/secureboot/(?:\*\.key|ci-sb-db\.key)")
    assert_re = re.compile(r"(?:test\s+-z\s+\"?\$\(\s*find|!\s*find|!\s+test\s+-e)[^;&|]*(?:-name\s+['\"]?(?:\*\.key|ci-sb-db\.key)|/usr/lib/yubiOS/secureboot/ci-sb-db\.key)")
    hits, strip_stage = [], None
    for c in chain:
        body = base_body[last_copy + 1:] if c == base_idx else stages[c][2]
        found = [(line, a) for line, k, a in body if k == "RUN" and rm_re.search(a) and assert_re.search(a)]
        if found and strip_stage is None:
            strip_stage = c
        hits += found
    if not hits:
        g.fail("no RUN after `COPY usr/ /usr/` both removes /usr/lib/yubiOS/secureboot/*.key (or ci-sb-db.key) and asserts none remain")
        return g
    # The exported rootfs must be flattened from the stripping stage (or one derived from it).
    exported = None
    for alias, parent, body, _ in stages:
        if alias == "rootfs" and parent == "scratch":
            for _, k, a in body:
                m = re.match(r"--from=(\S+)\s+/\s+/\s*$", a) if k == "COPY" else None
                if m:
                    exported = m.group(1)
    if exported is not None:
        ok_aliases = {stages[c][0] for c in chain if chain.index(c) >= chain.index(strip_stage) and stages[c][0]}
        if exported not in ok_aliases:
            g.fail(f"`FROM scratch AS rootfs` copies from {exported}, which precedes the key-stripping stage")
    g.facts["strip_runs_at_lines"] = [h[0] for h in hits]
    g.facts["strip_stage"] = stages[strip_stage][0] or stages[strip_stage][1]
    g.facts["rootfs_copied_from"] = exported
    return g


def rego_rules(text: str) -> list[str]:
    body = "\n".join(line.split("#", 1)[0] for line in text.splitlines())
    rules = []
    for m in re.finditer(r"^allow\s+if\b", body, re.M):
        rest = body[m.end():]
        if rest.lstrip().startswith("{"):
            depth, j = 0, rest.index("{")
            for k in range(j, len(rest)):
                depth += {"{": 1, "}": -1}.get(rest[k], 0)
                if depth == 0:
                    rules.append(rest[j + 1:k])
                    break
        else:
            rules.append(rest.split("\n", 1)[0])
    return rules


def g11_syft(root: Path) -> Gate:
    g = Gate("G11", "syft-scanner-pin")
    want = pinned_image_digest(root, "docker.io/docker/buildkit-syft-scanner")
    if not want:
        g.fail("PINNED.md has no docker.io/docker/buildkit-syft-scanner digest row")
        return g
    rego = read(root, "yubiOS.rego")
    rules = [r for r in rego_rules(rego) if "buildkit-syft-scanner" in r or "syft_scanner" in r]
    if not rules:
        g.fail("yubiOS.rego has no allow rule for buildkit-syft-scanner")
        return g
    literal_ok = canonical_rule = False
    for r in rules:
        refs = re.findall(r"\"(docker\.io/docker/buildkit-syft-scanner[^\"]*)\"", r)
        for ref in refs:
            if "@sha256:" not in ref and "==" in r:
                g.fail(f"yubiOS.rego admits the mutable tag {ref}")
            elif "@sha256:" in ref:
                if ref.split("@", 1)[1] == want:
                    literal_ok = True
                else:
                    g.fail(f"yubiOS.rego pins {ref.split('@', 1)[1]} != PINNED.md {want}")
        if "input.image.isCanonical" in r and (re.search(r"\bsyft_scanner\w*\(", r) or "buildkit-syft-scanner" in r):
            canonical_rule = True
    # A named digest constant (`syft_scanner_digest := "sha256:..."`) the allow rule matches against.
    body = "\n".join(line.split("#", 1)[0] for line in rego.splitlines())
    for m in re.finditer(rf"^syft_scanner_digest\s*:?=\s*\"(sha256:{HEX64})\"", body, re.M):
        if m.group(1) == want:
            literal_ok = True
        else:
            g.fail(f"yubiOS.rego syft_scanner_digest {m.group(1)} != PINNED.md {want}")
    if canonical_rule and not literal_ok:
        bake = read(root, "yubiOS-bake.hcl")
        m = re.search(rf"buildkit-syft-scanner[\w:.-]*@(sha256:{HEX64})", bake)
        if not m:
            g.fail("yubiOS.rego requires a canonical syft ref but yubiOS-bake.hcl pins no buildkit-syft-scanner digest")
        elif m.group(1) != want:
            g.fail(f"yubiOS-bake.hcl syft digest {m.group(1)} != PINNED.md {want}")
    elif not literal_ok:
        g.fail("yubiOS.rego neither pins the PINNED.md syft digest nor requires input.image.isCanonical for it")
    g.facts.update(pinned=want, literal_digest_rule=literal_ok, canonical_rule=canonical_rule)
    return g


def g12_patches(root: Path) -> Gate:
    g = Gate("G12", "uboot-patch-pins")
    wf = root / ".github/workflows/ci_firmware-rk.yml"
    if not wf.is_file():
        g.fail("missing .github/workflows/ci_firmware-rk.yml")
        return g
    # A patch path may appear in several steps (the step that verifies and applies it, plus
    # summary/provenance steps that only record it). It is pinned when at least one step that
    # names the path also carries its exact sha256.
    referenced, pinned = {}, set()
    for _, _, step in iter_steps(load_yaml(wf)):
        blob = "\n".join(str(v) for _, v in walk({"env": step.get("env") or {}, "run": step.get("run") or "", "with": step.get("with") or {}}))
        paths = sorted(set(re.findall(r"firmware/u-boot/[\w.+-]+\.patch", blob)))
        hexes = set(re.findall(rf"\b{HEX64}\b", blob))
        for rel in paths:
            f = root / rel
            if not f.is_file():
                g.fail(f"{rel} referenced by ci_firmware-rk.yml does not exist")
                continue
            got = hashlib.sha256(f.read_bytes()).hexdigest()
            referenced[rel] = got
            if got in hexes:
                pinned.add(rel)
    for rel, got in sorted(referenced.items()):
        if rel not in pinned:
            g.fail(f"{rel}: sha256 {got} is not pinned in the ci_firmware-rk.yml step that applies it")
    for f in sorted((root / "firmware/u-boot").glob("*.patch")):
        rel = f.relative_to(root).as_posix()
        if rel not in referenced:
            g.fail(f"{rel} is not applied (or not pinned) by ci_firmware-rk.yml")
    if not any(re.search(r"/0003-[^/]*\.patch$", r) for r in referenced):
        g.fail("no firmware/u-boot/0003-*.patch (RK3399 SDHCI divider fix) is pinned in ci_firmware-rk.yml")
    g.facts["patches"] = referenced
    return g


def g13_scripts(root: Path) -> Gate:
    g = Gate("G13", "owner-scripts")
    for rel in OWNER_SCRIPTS + ("scripts/flash-device-e2e.sh", "scripts/build-board-sd-image.sh"):
        p = root / rel
        if not p.is_file():
            g.fail(f"missing {rel}")
            continue
        if not p.stat().st_mode & (stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH):
            g.fail(f"{rel} is not executable")
        if not p.read_bytes().startswith(b"#!"):
            g.fail(f"{rel} has no shebang")
        r = subprocess.run(["bash", "-n", str(p)], capture_output=True, text=True)
        if r.returncode:
            g.fail(f"{rel}: bash -n failed: {r.stderr.strip()[:200]}")
    return g


# ---------------------------------------------------------------- release gates

def r1_docs(root: Path, tag: str) -> Gate:
    g = Gate("R1", "release-docs")
    texts = read(root, "TECHNICAL_PREVIEW.md") + read(root, "docs/TECHNICAL_PREVIEW.md")
    if tag not in re.findall(r"\bv\d+\.\d+\.\d+(?:-[\w.]+)?\b", texts):
        g.fail(f"TECHNICAL_PREVIEW.md does not mention release tag {tag}")
    return g


def r2_gate_status(g8: Gate) -> Gate:
    g = Gate("R2", "release-gate-status")
    tiers = g8.facts.get("tiers", {})
    status = g8.facts.get("status", {})
    if not tiers:
        g.fail("Gate Status could not be parsed (see G8)")
    if tiers.get("OMN-215") != "P1":
        g.fail("OMN-215 must remain a P1 readiness gate")
    # Require positive closure. Missing rows must fail even when only R2 is inspected.
    not_closed = sorted(set(tiers) - set(status.get("Closed", [])), key=lambda s: int(s.split("-")[1]))
    for issue in not_closed:
        if tiers.get(issue) in ("P0", "P1"):
            g.fail(f"{issue} ({tiers[issue]}) is not Closed at release")
    g.facts["open_p0_p1"] = [i for i in not_closed if tiers.get(i) in ("P0", "P1")]
    return g


def r3_registers(root: Path) -> Gate:
    g = Gate("R3", "release-registers")
    todo = md_section(read(root, "docs/TODO.md"), "Beta (v0.9.0-beta.1) Gate Tracking")
    blockers = md_section(read(root, "docs/BLOCKERS.md"), "Active Blockers")
    if not re.search(r"^[-*] \[[ xX]\] P[01]\b", todo, re.M) or not md_table_rows(blockers):
        g.fail("missing Beta task list or Active Blockers table")
    for line in todo.splitlines():
        if re.search(r"^\s*[-*]\s+\[ \]\s+P[01]\b", line):
            g.fail(f"open TODO: {line[:70]}")
    for row in md_table_rows(blockers)[1:]:
        if re.search(r"\bP[01]\b", " ".join(row)):
            g.fail(f"active blocker: {row[0]}")
    return g


def http(url: str, headers: dict, method: str = "GET"):
    req = urllib.request.Request(url, headers={"User-Agent": "yubiOS-verify-beta-gates", **headers}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, b""


def gh_headers() -> dict:
    h = {"Accept": "application/vnd.github+json"}
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h


ACCEPT_INDEX = "application/vnd.oci.image.index.v1+json, application/vnd.docker.distribution.manifest.list.v2+json"


def registry_status(token_url: str, manifest_url: str) -> int:
    st, body = http(token_url, {})
    if st != 200:
        return st
    tok = json.loads(body)["token"]
    return http(manifest_url, {"Authorization": f"Bearer {tok}", "Accept": ACCEPT_INDEX}, "HEAD")[0]


def o1_base(root: Path) -> Gate:
    g = Gate("O1", "base-digest-alive")
    d = pinned_image_digest(root, "quay.io/fedora/fedora-bootc")
    if not d:
        g.fail("no pinned fedora-bootc digest")
        return g
    q = registry_status("https://quay.io/v2/auth?service=quay.io&scope=repository:fedora/fedora-bootc:pull",
                        f"https://quay.io/v2/fedora/fedora-bootc/manifests/{d}")
    m = registry_status("https://auth.docker.io/token?service=registry.docker.io&scope=repository:0mniteck/build-cache:pull",
                        f"https://registry-1.docker.io/v2/0mniteck/build-cache/manifests/{d}")
    g.facts.update(digest=d, quay_status=q, mirror_status=m)
    if q != 200 and m != 200:
        g.fail(f"pinned base {d} is gone from quay.io (HTTP {q}) and absent from the build-cache mirror (HTTP {m})")
    return g


def o2_syft(root: Path) -> Gate:
    g = Gate("O2", "syft-digest-alive")
    d = pinned_image_digest(root, "docker.io/docker/buildkit-syft-scanner")
    if not d:
        g.fail("no pinned buildkit-syft-scanner digest")
        return g
    s = registry_status("https://auth.docker.io/token?service=registry.docker.io&scope=repository:docker/buildkit-syft-scanner:pull",
                        f"https://registry-1.docker.io/v2/docker/buildkit-syft-scanner/manifests/{d}")
    g.facts.update(digest=d, status=s)
    if s != 200:
        g.fail(f"buildkit-syft-scanner {d} does not resolve on Docker Hub (HTTP {s})")
    return g


def o3_antimony(root: Path) -> Gate:
    g = Gate("O3", "antimony-assets")
    tag = re.search(r"chromium-provenance/releases/download/(antimony-v[\w.-]+)/", read(root, "Containerfile"))
    if not tag:
        g.fail("no Antimony tag in Containerfile")
        return g
    st, body = http(f"https://api.github.com/repos/yubi-OS/chromium-provenance/releases/tags/{tag.group(1)}", gh_headers())
    if st != 200:
        g.fail(f"release {tag.group(1)}: HTTP {st}")
        return g
    assets = {a["name"]: (a.get("digest") or "") for a in json.loads(body).get("assets", [])}
    for row in pinned_table(root, "yubi-OS Release Binaries"):
        if len(row) >= 6 and tag.group(1) in row[0]:
            name = row[2].strip("`").rsplit("/", 1)[-1]
            want = re.search(HEX64, row[4])
            if want and assets.get(name) != f"sha256:{want.group(0)}":
                g.fail(f"{name}: release digest {assets.get(name) or 'missing'} != PINNED sha256:{want.group(0)}")
    return g


def cut_rule_workflows(root: Path) -> list[str]:
    body = md_section(read(root, "docs/BETA.md"), "Cut Rule for v0.9.0-beta.1")
    for line in body.splitlines():
        if "green on the tagged commit" in line:
            return re.findall(r"`([\w.-]+\.yml)`", line)
    return []


def check_rehearsal(root: Path, run: dict, g: Gate) -> None:
    # The closing docs commit necessarily has a different SHA. Bind the prior
    # run to the implementation and tests instead of accepting an older green.
    for path in ("scripts/verify-beta-gates.py", "tests/unit/test-verify-beta-gates.bats",
                 "tests/unit/test_beta_release.py", ".github/workflows/yubiOS-ci.yml"):
        if not (root / path).is_file():
            g.fail(f"OMN-215: missing rehearsal input {path}")
            continue
        blob = subprocess.check_output(["git", "hash-object", "--no-filters", path], cwd=root, text=True).strip()
        status, body = http(f"{API}/contents/{path}?ref={run['head_sha']}", gh_headers())
        if status != 200 or json.loads(body).get("sha") != blob:
            g.fail(f"OMN-215: rehearsal did not cover current {path}")


def o4_ci(root: Path, g8: Gate, sha: str, *, final: bool = False) -> Gate:
    g = Gate("O4", "ci-evidence")
    api = API
    for kind, ident in dict.fromkeys(g8.facts.get("evidence_refs", [])):
        url = f"{api}/actions/runs/{ident}" if kind == "run" else f"{api}/pulls/{ident}"
        st, body = http(url, gh_headers())
        data = json.loads(body) if st == 200 else {}
        if kind == "run" and data.get("conclusion") != "success":
            g.fail(f"evidence run {ident}: HTTP {st}, conclusion={data.get('conclusion')}")
        if kind == "run" and ident in g8.facts.get("rehearsal_runs", []):
            if (data.get("path") != ".github/workflows/yubiOS-ci.yml" or data.get("head_branch") != "main"
                    or data.get("event") != "workflow_dispatch" or data.get("status") != "completed"
                    or ident == os.environ.get("GITHUB_RUN_ID")):
                g.fail(f"OMN-215: {ident} is not a completed prior yubiOS-ci.yml dispatch on main")
            elif data.get("conclusion") == "success":
                check_rehearsal(root, data, g)
        if kind == "pr" and not data.get("merged_at"):
            g.fail(f"evidence PR #{ident} is not merged (HTTP {st})")
    wfs = cut_rule_workflows(root)
    missing = CUT_WORKFLOWS - set(wfs)
    if missing:
        g.fail(f"Cut Rule omits required workflows: {sorted(missing)}")
    running = os.environ.get("GITHUB_WORKFLOW_REF", "")
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        g.fail("release mode needs --sha (full commit SHA)")
        return g
    for wf in wfs:
        # Only the currently executing release preflight can defer itself.
        if (not final and wf == "yubiOS-ci.yml" and os.environ.get("GITHUB_SHA") == sha
                and running.startswith(f"{REPOSITORY}/.github/workflows/{wf}@")):
            g.facts.setdefault("deferred_self", []).append(wf)
            continue
        st, body = http(f"{api}/actions/workflows/{wf}/runs?head_sha={sha}&status=success&per_page=1", gh_headers())
        runs = json.loads(body).get("workflow_runs", []) if st == 200 else []
        if not runs or runs[0].get("head_sha") != sha or runs[0].get("conclusion") != "success":
            g.fail(f"{wf}: no successful run at {sha[:12]} (HTTP {st})")
        else:
            g.facts.setdefault("workflow_runs", {})[wf] = runs[0]["id"]
    g.facts["cut_rule_workflows"] = wfs
    return g


def github_json(path: str) -> dict:
    status, body = http(f"{API}/{path}", gh_headers())
    if status != 200:
        raise ValueError(f"{path}: HTTP {status}")
    return json.loads(body)


def completed_dispatch(run_id: int, workflow: str, sha: str) -> dict:
    run = github_json(f"actions/runs/{run_id}")
    if (run["id"] != run_id or run["path"] != f".github/workflows/{workflow}"
            or run["event"] != "workflow_dispatch" or run["head_sha"] != sha
            or run["status"] != "completed" or run["conclusion"] != "success"):
        raise ValueError(f"{run_id}: need a successful {workflow} dispatch at {sha}")
    return run


def check_reports(run: dict, tag: str) -> None:
    # A green ordinary build uploads artifacts too. Check both reports from this
    # specific attempt, including the full set of online and offline verdicts.
    expected = {f"G{i}" for i in range(1, 14)} | {"R1", "R2", "R3", "O1", "O2", "O3", "O4"}
    for arch in ("amd64", "arm64"):
        name = f"beta-gates-{arch}"
        with tempfile.TemporaryDirectory() as d:
            subprocess.run(["gh", "run", "download", str(run["id"]), "--repo", REPOSITORY,
                            "--name", name, "--dir", d], check=True, timeout=120)
            report = json.loads((Path(d) / f"{name}.json").read_text(encoding="utf-8"))
        gates = report["gates"]
        if (report["phase"] != "preflight" or report["release_tag"] != tag
                or report["sha"] != run["head_sha"] or report["run_id"] != str(run["id"])
                or report["run_attempt"] != str(run["run_attempt"])
                or report["ok"] is not True or report["network"] is not True or report["skipped"] != []
                or len(gates) != len(expected) or {gate["id"] for gate in gates} != expected
                or any(gate["ok"] is not True for gate in gates)):
            raise ValueError(f"{name}: incomplete or mismatched release preflight")


def check_media(run: dict, tag: str) -> list[str]:
    # The installer job verifies the keyless signatures before it splits and
    # uploads media. A successful matrix with release-assets skipped is insufficient.
    jobs = github_json(f"actions/runs/{run['id']}/attempts/{run['run_attempt']}/jobs?per_page=100")["jobs"]
    boards = ("rock5b-rk3588", "rockpro64-rk3399", "x86_64-uefi")
    successful = {j["name"]: j for j in jobs if j["conclusion"] == "success"}
    signing = successful.get(f"Keyless-sign and attach media to {tag}")
    if not signing or not all(f"Self-service media ({b}, owner-setup-mode)" in successful for b in boards):
        raise ValueError(f"missing successful board build or installer signing job for {tag}")
    data = json.loads(subprocess.check_output(
        ["gh", "release", "view", tag, "--repo", REPOSITORY, "--json", "tagName,assets"], timeout=60))
    if data["tagName"] != tag:
        raise ValueError("wrong release tag")
    # --clobber can leave unrelated or stale assets on a draft. Only count
    # uploads made during this attempt's successful signing job.
    start, end = (datetime.fromisoformat(signing[k].replace("Z", "+00:00"))
                  for k in ("started_at", "completed_at"))
    names = {a["name"] for a in data["assets"] if a["size"] > 0 and a["state"] == "uploaded"
             and start <= datetime.fromisoformat(a["createdAt"].replace("Z", "+00:00")) <= end}
    required = {"SHA256SUMS", "SHA256SUMS.sigstore.json"}
    for board in boards:
        stem = f"yubios-{board}"
        image = stem + ".img.zst"
        required.update((stem + ".MANIFEST.txt", image + ".sigstore.json"))
        parts = sorted(n for n in names if n.startswith(image + ".part") and n != image + ".parts.sha256")
        if parts:
            if image in names or len(parts) < 2 or parts != [f"{image}.part{i:02d}" for i in range(len(parts))]:
                raise ValueError(f"ambiguous or incomplete split image: {image}")
            required.add(image + ".parts.sha256")
        else:
            required.add(image)
    if required - names:
        raise ValueError(f"missing media assets: {sorted(required - names)}")
    return sorted(names)


def o5_release(root: Path, tag: str, sha: str, release_id: int, installer_id: int) -> Gate:
    """Read-only final check from the frozen checkout, after the preflight exits."""
    g = Gate("O5", "completed-release")
    g.facts.update(release_run=release_id, installer_run=installer_id, sha=sha, tag=tag)
    try:
        head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
        if head != sha or subprocess.check_output(["git", "status", "--porcelain"], cwd=root):
            raise ValueError("final verification requires a clean checkout of --sha")
        ref = github_json(f"git/ref/tags/{tag}")["object"]
        if ref["type"] == "tag":
            ref = github_json(f"git/tags/{ref['sha']}")["object"]
        if ref["type"] != "commit" or ref["sha"] != sha:
            raise ValueError(f"{tag} does not resolve to {sha}")
        release = completed_dispatch(release_id, "yubiOS-ci.yml", sha)
        installer = completed_dispatch(installer_id, "ci_mkosi-installer.yml", sha)
        check_reports(release, tag)
        g.facts["assets"] = check_media(installer, tag)
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError, AttributeError) as exc:
        g.fail(f"cannot verify release receipts: {exc}")
    return g


# ---------------------------------------------------------------- main

def list_inputs(root: Path) -> list[str]:
    """Every file a gate reads: the fixed globs, Gate Status evidence paths, INSTALL.md link targets."""
    pats = list(INPUT_GLOBS)
    for row in md_table_rows(md_section(read(root, "docs/BETA.md"), "Gate Status"))[1:]:
        if len(row) >= 4:
            pats += re.findall(r"`([\w.*/-]+/[\w.*/-]+|[\w.-]+\.(?:md|sh|py|yml|toml|rego|hcl|patch))`", row[3])
    for rel in re.findall(r"\]\((?!https?:|#)([^)#\s]+)", read(root, "docs/INSTALL.md")):
        target = (root / "docs" / rel).resolve()
        if target.is_relative_to(root):
            pats.append(target.relative_to(root).as_posix())
    out = set()
    for pat in pats:
        for p in glob.glob(str(root / pat)):
            if os.path.isfile(p):
                out.add(Path(p).relative_to(root).as_posix())
    return sorted(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", default=".", help="repository root")
    ap.add_argument("--offline", action="store_true", help="run the offline repo-level gate set (always on)")
    ap.add_argument("--release-tag", default="", help="tag being cut (e.g. v0.9.0-beta.1): adds release and online gates")
    ap.add_argument("--no-network", action="store_true", help="with --release-tag, skip the online O-gates")
    ap.add_argument("--sha", default="", help="commit the release tag points at (O4)")
    ap.add_argument("--finalize-run", type=int, help="completed release-mode yubiOS-ci.yml run ID")
    ap.add_argument("--installer-run", type=int, help="completed signed-media ci_mkosi-installer.yml run ID")
    ap.add_argument("--skip", default="", help="comma-separated gate ids to skip (recorded in the report)")
    ap.add_argument("--json", default="", help="write the machine report to this path")
    ap.add_argument("--list-inputs", action="store_true", help="print the repo files the gates read, then exit")
    a = ap.parse_args(argv)
    root = Path(a.repo).resolve()
    if not (root / "PINNED.md").is_file():
        print(f"usage error: {root} has no PINNED.md", file=sys.stderr)
        return 2
    if a.release_tag and not re.fullmatch(r"v\d+\.\d+\.\d+(?:-[\w.]+)?", a.release_tag):
        print(f"usage error: --release-tag {a.release_tag!r} is not a vX.Y.Z[-suffix] tag", file=sys.stderr)
        return 2
    final = a.finalize_run is not None or a.installer_run is not None
    if final and (not a.release_tag or not re.fullmatch(r"[0-9a-f]{40}", a.sha)
                  or min(a.finalize_run or 0, a.installer_run or 0) < 1 or a.no_network or a.list_inputs):
        ap.error("final verification needs both run IDs, --release-tag, full --sha and network access")
    if a.release_tag and a.skip:
        ap.error("--skip is unavailable in release mode")
    if a.list_inputs:
        print("\n".join(list_inputs(root)))
        return 0
    skip = {s.strip() for s in a.skip.split(",") if s.strip()}
    offline = [g1_base, g2_dhi, g3_actions, g4_antimony, g5_adr, g6_groups, g7_docs, g8_gate_status,
               g9_kargs, g10_key_strip, g11_syft, g12_patches, g13_scripts]
    gates = []
    for fn in offline:
        gates.append(fn(root))
    g8 = next(g for g in gates if g.gid == "G8")
    if a.release_tag:
        gates += [r1_docs(root, a.release_tag), r2_gate_status(g8), r3_registers(root)]
        if not a.no_network:
            gates += [o1_base(root), o2_syft(root), o3_antimony(root), o4_ci(root, g8, a.sha, final=final)]
            if final:
                gates.append(o5_release(root, a.release_tag, a.sha, a.finalize_run, a.installer_run))
    gates = [g for g in gates if g.gid not in skip]
    for g in gates:
        print(f"{'PASS' if g.ok else 'FAIL'} {g.gid} {g.name}" + ("" if g.ok else ": " + "; ".join(g.errors)))
    report = {"repo": str(root), "release_tag": a.release_tag, "network": bool(a.release_tag) and not a.no_network,
              "skipped": sorted(skip), "gates": [g.as_dict() for g in gates], "ok": all(g.ok for g in gates)}
    report.update(sha=a.sha, run_id=os.environ.get("GITHUB_RUN_ID"),
                  run_attempt=os.environ.get("GITHUB_RUN_ATTEMPT"),
                  phase="final" if final else "preflight" if a.release_tag else "offline",
                  release_verified=final and report["ok"])
    if a.release_tag:
        print(f"RELEASE phase={report['phase']} release_verified={report['release_verified']}")
    if a.json:
        Path(a.json).write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"SUMMARY {sum(g.ok for g in gates)}/{len(gates)} gates pass" + (f" (skipped {sorted(skip)})" if skip else ""))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
