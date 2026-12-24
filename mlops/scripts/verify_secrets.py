"""Lightweight secret-hygiene scanner for PigFarm AI MLOps.

Checks repository source/config files (excluding .git, .venv, datasets, logs,
and binary artifacts) for common hardcoded credential patterns and forbidden
committed .env files. Never prints matched secret values.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

SKIP_DIRS = {
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    "dist",
    "logs",
    "artifacts",
    "mlruns",
    "mlartifacts",
}
SKIP_PREFIXES = (
    "datasets/raw",
    "datasets/processed",
    "datasets/splits",
)
SKIP_EXTS = {
    ".joblib",
    ".onnx",
    ".pt",
    ".pkl",
    ".db",
    ".sqlite",
    ".sqlite3",
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".bmp",
    ".mp4",
    ".mkv",
    ".avi",
    ".zip",
    ".pdf",
    ".docx",
    ".pyc",
    ".jsonl",
}

SECRET_PATTERNS = [
    ("private_key_block", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    ("github_token", re.compile(r"\bgh[pousr]_[A-Za-z0-9_]{30,}\b")),
    ("openai_key", re.compile(r"\bsk-[A-Za-z0-9]{20,}\b")),
    ("google_api_key", re.compile(r"\bAIza[0-9A-Za-z\-_]{35}\b")),
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
]

DUMMY_TEST_FIXTURE_MARKERS = (
    "sk-live-12345",
    "test-fake-key",
    "dummy-secret",
    "example-key",
    "secret-scan: allow-test-fixture",
)


def _is_allowlisted_test_fixture(rel_path: str, line: str) -> bool:
    if not rel_path.startswith("tests/"):
        return False
    return any(marker in line for marker in DUMMY_TEST_FIXTURE_MARKERS)


def scan_repository(root: Path = PROJECT_ROOT) -> list[dict[str, object]]:
    findings: list[dict[str, object]] = []

    for path in root.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(root).as_posix()
        parts = set(path.relative_to(root).parts)
        if parts & SKIP_DIRS:
            continue
        if rel.startswith(SKIP_PREFIXES):
            continue
        if path.suffix.lower() in SKIP_EXTS:
            continue
        # Allow .env.example, flag real .env files only if tracked/present as .env.*
        if path.name == ".env" or (path.name.startswith(".env.") and path.name != ".env.example"):
            findings.append({"file": rel, "line": 0, "rule": "forbidden_env_file"})
            continue

        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue

        for lineno, line in enumerate(text.splitlines(), start=1):
            if _is_allowlisted_test_fixture(rel, line):
                continue
            for rule_name, pattern in SECRET_PATTERNS:
                if pattern.search(line):
                    findings.append({"file": rel, "line": lineno, "rule": rule_name})

    return findings


def main() -> int:
    findings = scan_repository(PROJECT_ROOT)
    if findings:
        print(f"SECRET CHECK FAILED: {len(findings)} potential issue(s) found:")
        for item in findings:
            print(f"  - {item['file']}:{item['line']} ({item['rule']})")
        return 1
    print("SECRET CHECK PASSED: zero hardcoded secrets or forbidden .env files detected.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
