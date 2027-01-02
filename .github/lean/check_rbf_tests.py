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
PRIVATE = {
    "test-q46.Vector.test_boundary",
    "test-q46.Vector.test_permutation",
    "test-q46.Vector.test_single_message",
    "test-passive.TestOldInputs.test_frozen_reader",
}


def passed(xml):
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
        skipped = case.find("skipped")
        if skipped is not None:
            if name not in PRIVATE or os.environ.get("Q46_INPUTS"):
                raise ValueError(f"Unexpected skip: {name}")
            print(f"{name}: skipped without Q46_INPUTS ({skipped.get('message')})")
            continue
        counts[cls.split(".")[0]] += 1
    return counts


def inventory(main_xml, early_xml):
    # Count a pytest module only when at least one case passed. Read actual
    # standalone calls from the sibling job instead of exempting a static list.
    research = Path(".github/lean/rbf-research.sh").read_text()
    siblings = re.findall(
        r'^"\$python" tools/rbf-field/(test[\w-]+)\.py\b', research, re.MULTILINE
    )
    counts = [passed(main_xml), passed(early_xml)]
    files = {p.stem for p in TOOLS.glob("test*.py")}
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
