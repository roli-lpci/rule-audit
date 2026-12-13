"""Run Rule Audit over a recursive glob and publish a concise Actions summary."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path


def workspace_files(workspace: Path, pattern: str) -> list[Path]:
    requested = Path(pattern)
    if requested.is_absolute():
        requested = requested.relative_to(workspace)
    if requested.anchor or ".." in requested.parts or not requested.parts:
        raise ValueError("path pattern must stay inside the workspace")

    files = []
    for path in sorted(workspace.glob(str(requested))):
        resolved = path.resolve()
        if not resolved.is_relative_to(workspace):
            raise ValueError("a matched path resolves outside the workspace")
        if resolved.is_file():
            files.append(path.relative_to(workspace))
    return files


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
