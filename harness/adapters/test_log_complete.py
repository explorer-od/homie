"""Test that adapters leave the telling to the log, so nothing gets round its list (ADP-2)."""

import ast
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUTPUTS = {"print", "stdout", "stderr", "warn", "basicConfig", "addHandler", "getLogger"}
KNOWN = {
    ("adk/engine.py", "getLogger"),  # makes a noisy library quiet
    ("mcp_client/client.py", "getLogger"),
    ("file_log/file_log.py", "stderr"),  # the log's own way out when the disk is full
}


def _outputs(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
    names |= {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)}
    return names & OUTPUTS


def test_adp2_no_adapter_prints_or_keeps_a_log_of_its_own() -> None:
    """An adapter names a failure by raising it. The log of requests is where it is told."""
    code = [path for path in HERE.rglob("*.py") if not path.name.startswith("test_")]
    found = {(path.relative_to(HERE).as_posix(), name) for path in code for name in _outputs(path)}
    assert found == KNOWN
    for path in ("adk/engine.py", "mcp_client/client.py"):
        text = (HERE / path).read_text(encoding="utf-8")
        assert text.count("getLogger(") == text.count(".setLevel(logging.CRITICAL + 1)")
