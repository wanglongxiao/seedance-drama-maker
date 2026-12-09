#!/usr/bin/env python3
"""Offline staged/current/history scan. Findings contain fingerprints, never values."""
import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

MEDIA = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".mp4", ".mov", ".mp3", ".wav", ".pdf"}
RULES = {
    "provider-key": re.compile(rb"\b(?:AKLT|AKTP|AKIA|ASIA)[A-Za-z0-9]{16,}\b"),
    "uuid-key": re.compile(rb"\b[0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}\b"),
    "private-key": re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"),
    "signed-url": re.compile(rb"https?://[^\s\"<>`]+(?:X-Tos-Signature|X-Amz-Signature|x-tos-signature|x-amz-signature)=[a-fA-F0-9]{16,}[^\s\"<>`]*"),
    "resource-id": re.compile(rb"\b(?:ep-\d{12,}-[a-z0-9]+|bot-\d{12,}-[a-z0-9]+|sandbox-[a-z0-9]{12,})\b"),
    "deployed-host": re.compile(rb"https?://[a-z0-9]{10,}\.apigateway-[a-z0-9-]+\.apigw-byteplus\.com\b"),
    "literal-secret": re.compile(rb"""(?im)\b(?:api[_-]?key|ark_api_key|access[_-]?key|secret[_-]?key|access[_-]?token|session[_-]?secret|byteplus_ak|byteplus_sk|apikey|AESKey)\b["']?\s*(?:=|:)\s*["']([^"'\r\n]{16,})["']"""),
}
SAFE = re.compile(rb"(?i)^(?:\*+|x+|y+|your[-_ ][\w -]+|<[^>]+>|\$\{[^}]+\}|offline[-_][\w-]+|speakbuddy-local-session-secret|server-configured)$")


def git(*args):
    return subprocess.check_output(["git", *args], stderr=subprocess.DEVNULL)


def digest(value):
    return hashlib.sha256(value).hexdigest()


def scan(path, data):
    found = []
    name = Path(path).name
    if (name == ".env" or name.startswith(".env.") and not name.endswith((".example", ".sample", ".template"))
            or name in {"credentials.json", "id_rsa", "id_ed25519"}
            or name.endswith((".pem", ".key", ".p12", ".sqlite", ".db", ".log"))):
        found.append(("private-file", digest(data)))
    if Path(path).suffix.lower() in MEDIA:
        return found + [("media-review", digest(data))]
    if b"\0" in data[:8192]:
        return found
    for rule, pattern in RULES.items():
        for match in pattern.finditer(data):
            value = match.group(1) if rule == "literal-secret" else match.group()
            if not SAFE.fullmatch(value):
                found.append((rule, digest(value)))
    return sorted(set(found))


def current(staged):
    if staged:
        for raw in git("diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z").split(b"\0"):
            if raw:
                path = raw.decode("utf-8", "surrogateescape")
                yield path, git("show", ":" + path), None
    else:
        paths = set(git("ls-files", "-c", "-o", "--exclude-standard", "-z").split(b"\0"))
        for raw in sorted(paths):
            if not raw:
                continue
            path = raw.decode("utf-8", "surrogateescape")
            file = Path(path)
            if file.is_symlink():
                yield path, b"symlink:" + str(file.readlink()).encode(), None
            elif file.is_file():
                yield path, file.read_bytes(), None


def history():
    seen = set()
    for line in git("rev-list", "--objects", "--all").splitlines():
        parts = line.split(b" ", 1)
        if len(parts) != 2:
            continue
        oid, raw = parts
        if oid in seen or git("cat-file", "-t", oid.decode()).strip() != b"blob":
            continue
        seen.add(oid)
        yield raw.decode("utf-8", "surrogateescape"), git("cat-file", "blob", oid.decode()), oid.decode()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--staged", action="store_true")
    parser.add_argument("--history", action="store_true")
    parser.add_argument("--inventory", action="store_true", help="Read-only findings including baselined entries")
    args = parser.parse_args()
    root = Path(git("rev-parse", "--show-toplevel").decode().strip())
    import os
    os.chdir(root)
    baseline_path = root / ".security/baseline.json"
    baseline = json.loads(baseline_path.read_text()) if baseline_path.exists() else {}
    records = history() if args.history else current(args.staged)
    findings = []
    accepted = 0
    files = 0
    for path, data, oid in records:
        files += 1
        for rule, fingerprint in scan(path, data):
            key = f"{path}|{rule}|{fingerprint}" + (f"|{oid}" if args.history else "")
            allowed = key in baseline.get("history" if args.history else "current", {})
            if allowed:
                accepted += 1
            if args.inventory or not allowed:
                findings.append({"path": path, "rule": rule, "fingerprint": fingerprint,
                    **({"blob": oid} if oid else {}), "baselined": allowed})
    print(json.dumps({"files": files, "accepted": accepted, "findings": findings}, indent=2))
    return 1 if any(not f["baselined"] for f in findings) and not args.inventory else 0


if __name__ == "__main__":
    raise SystemExit(main())
