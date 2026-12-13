# Security Policy

## Report a vulnerability

Use the private contact listed in [Hermes Labs security.txt](https://hermes-labs.ai/.well-known/security.txt). Include the affected release or commit, the installation channel, and the expected and observed behavior. Redact credentials and private prompt text. Coordinate disclosure through the same channel before posting details publicly.

Use the issue tracker for detector quality and feature requests. Report security impacts such as unintended file access, sensitive output, or resource exhaustion through the private channel.

## Release coverage

Report issues against the current published Python release (`0.5.0`) or the exact GitHub Action or plugin version you use. Include the downstream package version for Homebrew or conda-forge installs. Security backports to older releases are not guaranteed.

## Trust boundaries

- The CLI and library read the text you select and analyze it locally. They call no model or network service. They receive the same file access as the process that runs them.
- Markdown, JSON, verbose output, and native integration reports can quote input. Review where your integration sends its output before auditing prompts with confidential text. An agent host can add an audit report to model context.
- Audit cost grows with the number of parsed rules. Use process resource limits if you expose Rule Audit as a service for untrusted inputs.
- The GitHub Action downloads the CLI from PyPI at setup and prints matched file names and aggregate counts to Actions logs and job summaries. Use a trusted checkout and the least permissions the workflow needs.
- Risk labels are heuristic observations about instruction text. Use them alongside application-specific checks and human review.

See [package verification in the README](README.md#package-verification).
