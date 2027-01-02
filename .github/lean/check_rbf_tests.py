"""Account for every test*.py at the dispatched revision in both Lean workflows."""

import os
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

TOOLS = Path("tools/rbf-field")
STANDALONE = {"test-condition", "test-transport-review"}
REQUIRED_Q46 = {
    "test-q46.Vector.test_boundary",
    "test-q46.Vector.test_permutation",
    "test-q46.Vector.test_single_message",
    "test-passive.TestOldInputs.test_frozen_reader",
}


def passed(xml, required=frozenset(), *, nested=False):
    """Use the full repository-relative module, excluding pytest class names."""
    counts = Counter()
    seen = set()
    for case in ET.parse(xml).iter("testcase"):
        cls = case.attrib["classname"].removeprefix("tools.rbf-field.")
        name = f"{cls}.{case.attrib['name']}"
        if name in seen:
            raise ValueError(f"Duplicate public test: {name}")
        seen.add(name)
        if case.find("failure") is not None or case.find("error") is not None:
            raise ValueError(f"Failed public test: {name}")
        if case.find("skipped") is not None:
            raise ValueError(f"Unexpected skip: {name}")
        parts = cls.split(".")
        if nested:
            if len(parts) < 2 or parts[0] != "tests":
                raise ValueError(f"Unexpected nested test path: {cls}")
            module = "/".join(parts[:2])
        else:
            module = parts[0]
        counts[module] += 1
    if not counts:
        raise ValueError(f"Empty pytest report: {xml}")
    if missing := required - seen:
        raise ValueError(f"Missing mandatory controls: {sorted(missing)}")
    return counts


def inventory(main_xml, early_xml, recovery_xml):
    # Count a pytest module only when at least one case passed. Read actual
    # standalone calls from the sibling job instead of exempting a static list.
    research = Path(".github/lean/rbf-research.sh").read_text()
    siblings = re.findall(
        r'^"\$python" tools/rbf-field/(test[\w-]+)\.py\b', research, re.MULTILINE
    )
    counts = [
        passed(main_xml),
        passed(early_xml, REQUIRED_Q46),
        passed(recovery_xml, nested=True),
    ]
    files = {
        p.relative_to(TOOLS).with_suffix("").as_posix() for p in TOOLS.rglob("test*.py")
    }
    for job in ("lean-check", "lean-run"):
        workflow = Path(f".github/workflows/{job}.yml").read_text()
        for script in ("rbf-research.sh", "rbf-later.sh"):
            call = f"run: bash .github/lean/{script}"
            if sum(line.strip() == call for line in workflow.splitlines()) != 1:
                raise ValueError(f"{job}: expected exactly one {call}")
        owners = Counter(siblings)
        owners.update(
            re.findall(
                r"^ +python3 tools/rbf-field/(test[\w-]+)\.py\b", workflow, re.MULTILINE
            )
        )
        owners.update(STANDALONE)
        for result in counts:
            owners.update(result.keys())
        duplicates = {k for k, n in owners.items() if n != 1}
        if set(owners) != files or duplicates:
            raise ValueError(
                f"{job}: missing={files - owners.keys()}, stale={owners.keys() - files}, "
                f"duplicate={duplicates}"
            )
    for result in counts:
        for path, n in sorted(result.items()):
            print(f"{path}.py: {n} passed")
    print(
        f"{len(files)} files across both jobs, {sum(map(len, counts))} in pytest, "
        f"{len(STANDALONE)} script checks here, others in rbf-research"
    )


if __name__ == "__main__":
    inventory(*sys.argv[1:])
    # Script-level assertions are not pytest test cases. Run with assertions
    # enabled, using hosted Chrome or a local Playwright browser installation.
    if "CHROMIUM" not in os.environ and (chrome := shutil.which("google-chrome")):
        os.environ["CHROMIUM"] = chrome
    for stem in sorted(STANDALONE):
        print(f"Running {stem}.py", flush=True)
        subprocess.run([sys.executable, "-B", TOOLS / f"{stem}.py"], check=True)
