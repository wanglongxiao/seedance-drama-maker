# Security

Keep credentials in project `.env` or a dedicated secret manager. Never commit
private runtime configuration, logs, databases or provider signing URLs.
Install the local hook: `bash scripts/install-security-hook.sh`.
Run `python3 scripts/security_scan.py` and `python3 scripts/security_scan.py --history`.
The hook checks staged bytes, including force-added ignored files. CI uses read-only
permissions and complete reachable history. Scanner output contains fingerprints only.
Public API host names and empty templates are allowed; resource IDs and signed URLs are checked.
New media must be independently reviewed before its exact content hash is registered.
The baseline is an exact inventory of pre-existing reviewed findings, not proof that
old disclosures have been deleted. New occurrences in other files or history blobs fail.
Do not expand the baseline merely to make CI pass. Report suspected exposure privately,
revoke affected credentials when authorized, and separately arrange history cleanup.

Gitleaks 8.30.1 provides a second independent scan in CI, pinned by SHA-256. Run `python3 scripts/gitleaks_current.py` and `gitleaks git --redact --ignore-gitleaks-allow --log-opts=--all --config .gitleaks.toml` locally. Only one exact verified public service hostname is allowlisted; no secret-key patterns are suppressed.
