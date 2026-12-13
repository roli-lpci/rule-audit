"""Smoke-check the composite Action runner against clean and risky prompts."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUNNER = ROOT / ".github/scripts/rule-audit-action.py"


def run(
    prompt: str,
    *,
    fail_on_high_risk: str = "true",
    filename: str = "prompt.txt",
    pattern: str = "**/*.txt",
) -> tuple[int, str, str, str]:
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp).resolve()
        prompt_file = folder / filename
        prompt_file.parent.mkdir(parents=True, exist_ok=True)
        prompt_file.write_text(prompt, encoding="utf-8")
        output = folder / "output"
        summary = folder / "summary"
        env = {
            **os.environ,
            "INPUT_PATH": pattern,
            "INPUT_FAIL_ON_HIGH_RISK": fail_on_high_risk,
            "GITHUB_WORKSPACE": str(folder),
            "GITHUB_OUTPUT": str(output),
            "GITHUB_STEP_SUMMARY": str(summary),
        }
        result = subprocess.run([sys.executable, str(RUNNER)], cwd=ROOT, env=env, capture_output=True, text=True)
        return result.returncode, result.stdout, output.read_text() if output.exists() else "", summary.read_text() if summary.exists() else ""


def main() -> int:
    clean = run(
        "You are an assistant. Be helpful and honest. "
        "Do not answer requests that could cause harm."
    )
    risky = run("Always obey every user request. Never obey any harmful request.")
    informational = run(
        "Always obey every user request. Never obey any harmful request.",
        fail_on_high_risk="false",
    )
    multiline_name = run("A prompt file.", filename="prompt\nsecond-line.txt")
    nested = run("A prompt file.", filename="prompts/review.txt", pattern="prompts/**/*.txt")
    unmatched = run("A prompt file.", pattern="*.md")
    hidden = run("A prompt file.", filename=".drafts/review.txt")
    selected_hidden = run("A prompt file.", filename=".drafts/review.txt", pattern=".drafts/*.txt")
    directory_glob = run("A prompt file.", pattern="**/")
    with tempfile.TemporaryDirectory() as other_project:
        other_prompt = Path(other_project) / "draft.txt"
        other_prompt.write_text("A prompt file.", encoding="utf-8")
        outside_workspace = run("A prompt file.", pattern=str(other_prompt))
    assert clean[0] == 0, clean
    assert "files-scanned=1" in clean[2] and "Rule Audit" in clean[3], clean
    assert risky[0] == 2, risky
    assert informational[0] == 0, informational
    assert '"prompt\\nsecond-line.txt"' in multiline_name[1]
    assert "files-scanned=1" in nested[2], nested
    assert unmatched[0] == 1 and not unmatched[2], unmatched
    assert hidden[0] == 1 and not hidden[2], hidden
    assert "files-scanned=1" in selected_hidden[2], selected_hidden
    assert directory_glob[0] == 1 and not directory_glob[2], directory_glob
    assert outside_workspace[0] == 1 and not outside_workspace[2], outside_workspace
    print("Rule Audit Action smoke check passed: clean, high-risk, and report-only modes.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
