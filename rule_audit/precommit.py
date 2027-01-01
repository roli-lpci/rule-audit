"""Pre-commit filename runner for rule-audit.

Findings are reported and the commit passes. With ``--strict`` as the first
argument, a HIGH or CRITICAL file fails the hook with exit status 2. A file that
cannot be audited always fails it with exit status 1.
"""

from __future__ import annotations

import shlex
import sys

from rule_audit import audit_file


def _audit_path(path: str, strict: bool) -> int:
    """Audit one prompt file. Returns 1 on error, 2 on a HIGH/CRITICAL file in strict mode, else 0."""
    try:
        report = audit_file(path)
    except FileNotFoundError:
        print(f"error: file not found: {path}", file=sys.stderr)
        return 1
    except IsADirectoryError:
        print(f"error: {path!r} is a directory, expected a text file.", file=sys.stderr)
        return 1
    except PermissionError:
        print(f"error: permission denied reading {path}", file=sys.stderr)
        return 1
    except UnicodeDecodeError:
        print(f"error: {path!r} is not a valid UTF-8 text file.", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"error during analysis of {path}: {exc}", file=sys.stderr)
        return 1

    print(f"==> {path}")
    print(report.summary())
    if report.risk_label in ("CRITICAL", "HIGH"):
        if strict:
            return 2
        print(f"  Warning: rated {report.risk_label}. The commit is not blocked.")
        print("  To block, add to this hook in .pre-commit-config.yaml: args: [--strict]")
        print(f"  To see the findings, install rule-audit with pip and run: rule-audit --file {shlex.quote(path)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    """Audit every filename supplied by pre-commit; a leading ``--strict`` blocks on HIGH/CRITICAL."""
    paths = list(sys.argv[1:] if argv is None else argv)
    strict = paths[:1] == ["--strict"]
    if strict:
        paths = paths[1:]
    if not paths:
        print("error: no prompt files provided", file=sys.stderr)
        return 1

    status = 0
    for path in paths:
        path_status = _audit_path(path, strict)
        if path_status == 1:
            status = 1
        elif path_status == 2 and status == 0:
            status = 2
    return status


if __name__ == "__main__":
    raise SystemExit(main())
