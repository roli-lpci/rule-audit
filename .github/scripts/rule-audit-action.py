"""Run Rule Audit over a recursive glob and publish a concise Actions summary."""

from __future__ import annotations

import glob
import json
import os
import subprocess
import sys
from collections.abc import Iterator
from importlib.metadata import version
from pathlib import Path


def workspace_matches(workspace: Path, directory: Path, parts: tuple[str, ...]) -> Iterator[Path]:
    if not parts:
        yield directory
        return

    component, remaining = parts[0], parts[1:]
    if component == "**":
        yield from workspace_matches(workspace, directory, remaining)
        for name in glob.iglob("*", root_dir=directory):
            path = directory / name
            if not path.is_symlink() and path.is_dir():
                yield from workspace_matches(workspace, path, parts)
            elif not remaining:
                yield path
        return

    for name in glob.iglob(component, root_dir=directory):
        path = directory / name
        if not remaining:
            yield path
        elif path.is_dir():
            if not path.resolve().is_relative_to(workspace):
                raise ValueError("a matched directory resolves outside the workspace")
            yield from workspace_matches(workspace, path, remaining)


def workspace_files(workspace: Path, pattern: str) -> list[Path]:
    requested = Path(pattern)
    if requested.is_absolute():
        requested = requested.relative_to(workspace)
    if requested.anchor or ".." in requested.parts or not requested.parts:
        raise ValueError("path pattern must stay inside the workspace")
    if os.path.basename(pattern) in {"", "."}:
        return []

    files = set()
    for path in workspace_matches(workspace, workspace, requested.parts):
        resolved = path.resolve()
        if not resolved.is_relative_to(workspace):
            raise ValueError("a matched path resolves outside the workspace")
        if resolved.is_file():
            files.add(path.relative_to(workspace))
    return sorted(files)


def main() -> int:
    pattern = os.environ.get("INPUT_PATH", "")
    if not pattern:
        print("INPUT_PATH must contain a file glob", file=sys.stderr)
        return 1

    workspace = Path(os.environ.get("GITHUB_WORKSPACE", os.getcwd())).resolve()
    try:
        files = workspace_files(workspace, pattern)
    except (OSError, RuntimeError, ValueError):
        print("Could not resolve Rule Audit files within the workspace", file=sys.stderr)
        return 1
    if not files:
        print(f"No files matched Rule Audit path pattern: {pattern!r}", file=sys.stderr)
        return 1

    fail_on_high_risk = os.environ.get("INPUT_FAIL_ON_HIGH_RISK", "true").lower()
    if fail_on_high_risk not in {"true", "false"}:
        print("INPUT_FAIL_ON_HIGH_RISK must be 'true' or 'false'", file=sys.stderr)
        return 1

    high_risk = False
    summaries: list[str] = []
    for path in files:
        safe_path = json.dumps(str(path), ensure_ascii=True).replace("`", "\\u0060")
        result = subprocess.run(
            [sys.executable, "-I", "-m", "rule_audit", f"--file={path}", "--format", "summary"],
            check=False,
            capture_output=True,
            text=True,
            cwd=workspace,
        )
        if result.returncode not in (0, 2):
            print(f"Rule Audit could not audit {safe_path} (exit {result.returncode})", file=sys.stderr)
            return 1
        output = result.stdout.strip()
        print(f"### {safe_path}\n\n{output}\n")
        summaries.append(f"### `{safe_path}`\n\n{output or 'No summary output.'}")
        if result.returncode == 2:
            high_risk = True

    output_file = os.environ.get("GITHUB_OUTPUT")
    if output_file:
        with open(output_file, "a", encoding="utf-8") as stream:
            stream.write(f"files-scanned={len(files)}\n")

    summary_file = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_file:
        with open(summary_file, "a", encoding="utf-8") as stream:
            stream.write("## Rule Audit\n\n")
            stream.write(f"Audited {len(files)} file(s) with Rule Audit {version('rule-audit')}.\n\n")
            stream.write("\n\n".join(summaries))
            stream.write("\n")

    return 2 if high_risk and fail_on_high_risk == "true" else 0


if __name__ == "__main__":
    raise SystemExit(main())
