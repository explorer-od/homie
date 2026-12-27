"""Independent pytest checks configured by a project, kept separate from traced routes."""

import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path


def pytest_checks(root: Path, cases: list[str]) -> dict:
    """Report each named test. Collection errors, skips and empty suites cannot pass."""
    for case in cases:
        file = (root / case.split("::")[0]).resolve()
        if not file.is_relative_to(root) or not file.is_file() or case.startswith("-"):
            return {"passed": False, "summary": f"Invalid verification test {case}"}
    with tempfile.TemporaryDirectory() as folder:
        report = Path(folder) / "report.xml"
        try:
            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "pytest",
                    "-q",
                    "-p",
                    "no:cacheprovider",
                    f"--junitxml={report}",
                    *cases,
                ],
                cwd=root,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=300,
                check=False,
            )
            tests = ET.parse(report).findall(".//testcase")
        except (OSError, ET.ParseError, subprocess.TimeoutExpired):
            return {"passed": False, "summary": "Verification did not produce a complete report."}
    rows = []
    for test in tests:
        ident = test.get("classname", "").replace(".", "/") + ".py::" + test.get("name", "")
        status = next((x.tag for x in test if x.tag in {"failure", "error", "skipped"}), "passed")
        rows.append({"test": ident, "status": status})
    passed = sum(row["status"] == "passed" for row in rows)
    ok = bool(rows) and passed == len(rows) and result.returncode == 0
    return {
        "passed": ok,
        "tests": rows,
        "summary": f"Independent tests · {passed}/{len(rows)} passed"
        + ("" if ok else " · verification failed"),
    }


RUNNERS = {"pytest": pytest_checks}


def verify(root: Path, cases: list[str], runner: str) -> dict:
    if runner not in RUNNERS:
        return {"passed": False, "summary": f"Unsupported verification runner: {runner}"}
    return RUNNERS[runner](root, cases)
