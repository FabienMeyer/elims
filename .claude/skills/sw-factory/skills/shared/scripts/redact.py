"""Mask runner credentials in text and structured outputs before publication."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
from collections.abc import Callable, Iterator
from functools import wraps
from pathlib import Path
from typing import Any, NoReturn

REDACTED = "[REDACTED]"
_SECRET_NAME = re.compile(r"TOKEN(?![A-Z])|SECRET|PASSWORD|PASSWD|API_KEY|PRIVATE_KEY|CREDENTIAL", re.IGNORECASE)
_TOKEN = re.compile(
    r"(?:ghp_(?!import-\d+\.\d+\.\d+(?:\.tar\.gz|-[a-zA-Z0-9_.-]+\.whl)\b)|ghs_|github_pat_|sk-ant-)[A-Za-z0-9_-]+"
)


def known_values() -> set[str]:
    """Read credentials at the output boundary, excluding empty settings."""
    return {value for name, value in os.environ.items() if value and _SECRET_NAME.search(name)}


def spans(value: str, secrets: set[str]) -> list[tuple[int, int]]:
    """Merge overlapping matches before replacing anything, including partial token matches."""
    matches = [match.span() for match in _TOKEN.finditer(value)]
    for secret in secrets:
        # A literal mask stays intact even if a configured value is a substring of it.
        source = value.replace(REDACTED, "\0" * len(REDACTED)) if secret in REDACTED else value
        start = source.find(secret)
        while start >= 0:
            matches.append((start, start + len(secret)))
            start = source.find(secret, start + 1)
    merged: list[tuple[int, int]] = []
    for start, end in sorted(matches):
        if merged and start < merged[-1][1]:
            merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
        else:
            merged.append((start, end))
    return merged


def text(value: str, secrets: set[str] | None = None) -> str:
    """Replace known values and recognized GitHub and Anthropic token formats."""
    parts: list[str] = []
    offset = 0
    for start, end in spans(value, known_values() if secrets is None else secrets):
        parts.extend((value[offset:start], REDACTED))
        offset = end
    parts.append(value[offset:])
    return "".join(parts)


def data(value: Any, secrets: set[str] | None = None) -> Any:
    """Return clean JSON data, including object keys, without mutating the input."""
    if secrets is None:
        secrets = known_values()
    if isinstance(value, str):
        # A model report can itself contain JSON (observations and follow-ups).
        if "\\" in value and '"' in value:
            value = _mask_escaped_json(value, secrets)
        return text(value, secrets)
    if isinstance(value, dict):
        return {data(key, secrets): data(item, secrets) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [data(item, secrets) for item in value]
    return value


class RedactionError(RuntimeError):
    """Output could not be made safe to publish."""


class ArgumentParser(argparse.ArgumentParser):
    """Sanitize diagnostics before argparse prints and exits."""

    def error(self, message: str) -> NoReturn:
        super().error(text(message))


def safe_cli[**P](main: Callable[P, int]) -> Callable[P, int]:
    """Keep preflight errors and uncaught runner diagnostics out of public tracebacks."""

    @wraps(main)
    def run(*args: P.args, **kwargs: P.kwargs) -> int:
        try:
            return main(*args, **kwargs)
        except Exception as error:
            print(f"error: {text(str(error))}", file=sys.stderr)
            return 1

    return run


def _files(directory: Path, stems: tuple[str, ...] = ()) -> Iterator[Path]:
    if directory.is_symlink() or directory.is_junction() or text(directory.name) != directory.name:
        raise RedactionError("Unsafe output directory")
    for path in directory.iterdir():
        if stems and not any(path.name.startswith(f"{stem}-") or path.name == f"{stem}.md" for stem in stems):
            continue
        if path.is_symlink() or path.is_junction() or text(path.name) != path.name:
            raise RedactionError("Unsafe output path")
        if path.is_dir():
            yield from _files(path)
        elif path.is_file():
            yield path
        else:
            raise RedactionError("Unsupported output file")


def _mask_escaped_json(raw: str, secrets: set[str]) -> str:
    """Decode escaped JSON strings before a plain match can mask just part of a token."""

    def replace(match: re.Match[str]) -> str:
        literal = match.group()
        if "\\" not in literal:
            return literal
        try:
            value = json.loads(literal)
        except json.JSONDecodeError:
            return literal
        clean = text(value, secrets)
        return literal if clean == value else json.dumps(clean)

    # Preserve formatting and duplicate keys. Consume an unterminated string once too,
    # letting json.loads reject it without rescanning from every escaped quote.
    return re.sub(r'"(?:[^"\\\r\n]++|\\.)*"?', replace, raw)


def manifest_start(identity: dict[str, Any]) -> dict[str, Any]:
    """Keep distinct run identities distinguishable after masking, including legacy events."""
    result = {"identity": data(identity)}
    if result["identity"] != identity:
        result["identity_sha256"] = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
    return result


def upgrade_start(event: dict[str, Any]) -> bool:
    """Preserve the original identity check before masking a legacy run-started event."""
    details = event.get("data")
    if event.get("kind") != "run-started" or not isinstance(details, dict) or "identity_sha256" in details:
        return False
    if not isinstance(details.get("identity"), dict):
        return False
    start = manifest_start(details["identity"])
    details.update(start)
    return "identity_sha256" in start


def _legacy_start(raw: str, clean: str) -> str:
    # An upload may include a previous run that hasn't been reopened yet.
    try:
        first = json.loads(raw.partition("\n")[0])
    except json.JSONDecodeError:
        return clean
    if isinstance(first, dict) and upgrade_start(first):
        _, separator, tail = clean.partition("\n")
        return json.dumps(data(first)) + separator + tail
    return clean


def _scan(directory: Path, *stems: str) -> None:
    from session_stream import redact_stream

    if not directory.exists() and not directory.is_symlink():
        return
    secrets = known_values()
    # Session-produced JSON receipts may contain escaped or non-ASCII credentials.
    escaped = {json.dumps(s, ensure_ascii=ascii_only)[1:-1] for s in secrets for ascii_only in (True, False)}
    plain = secrets | escaped
    for verify in (False, True):
        # Enumerate and read again so a late or incomplete write fails the chapter.
        for path in _files(directory, stems):
            raw = path.read_bytes().decode("utf-8", errors="surrogateescape")
            # A stream event is a JSON object. Restored transcripts can have any filename.
            decoded = redact_stream(raw) if "{" in raw else raw
            if "\\" in decoded:
                decoded = _mask_escaped_json(decoded, secrets)
            clean = text(decoded, plain)
            if raw == clean:
                continue
            if verify:
                raise RedactionError("Secret remains in runner output after redaction")
            if path.name == "events.jsonl":
                clean = _legacy_start(raw, clean)
            # Replace the directory entry without writing through a hard link.
            with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temporary:
                temporary.write(clean.encode("utf-8", errors="surrogateescape"))
            Path(temporary.name).replace(path)


def receipts(directory: Path, *stems: str) -> None:
    """Clean only this leaf's evidence before assessment or commit."""
    try:
        _scan(directory, *stems)
    except OSError:
        raise RedactionError("Cannot verify chapter receipts") from None


def uploads(log_dir: Path) -> None:
    """Check the entire directory collected by upload-artifact, including failed runs."""
    parent = log_dir.parent
    workflow = parent.parent.name == "artifacts" and parent.name in {"afk-delivery", "afk-planning", "afk-feature"}
    directory = parent if workflow else log_dir
    try:
        _scan(directory)
    except OSError:
        raise RedactionError("Cannot verify upload artifacts. Chapter stopped.") from None
