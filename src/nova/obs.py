"""Strict reader for Explorer's ``NOVA-OBS-ARCHIVE/0.1`` exports (experimental).

The archive is data interchange, not NOVA-IR: nothing here is executed or interpreted.
The reader accepts exactly the shape Explorer's ``research/nova-obs.js`` writes and
fails closed on anything else. Values are returned as parsed, never normalised.
A successful read says the file is well formed, not that its contents are true or authentic.

Note: the 1 MiB record limit is measured on Python's compact JSON, which can differ from
JavaScript's by a few bytes for numbers written in exponent form.
"""
import argparse
import hashlib
import json
import math
import sys
from typing import Any

from .errors import NovaError

ARCHIVE_FORMAT = "NOVA-OBS-ARCHIVE/0.1"
RECORD_FORMAT = "NOVA-OBS/0.1"
MAX_ARCHIVE_BYTES = 64 * 1024 * 1024
MAX_JSON_TOKENS = 500_000
MAX_RECORD_BYTES = 1024 * 1024
MAX_RECORDS = 10_000
MAX_DEPTH = 24

_ARCHIVE_KEYS = {"format", "formatVersion", "producer", "project", "exportedAt",
                 "recordCount", "observations", "compatibility"}
_TEXT_KEYS = ("id", "format", "kind", "title", "observedAt")
_JSON_KEYS = ("source", "conditions", "raw", "measurements", "hypothesis",
              "analysis", "references", "provenance")
_STRING_LISTS = ("modality", "tags", "limitations")
_RECORD_KEYS = set(_TEXT_KEYS + _JSON_KEYS + _STRING_LISTS)
_FORBIDDEN = {"__proto__", "prototype", "constructor"}


def _pairs(pairs: list) -> dict:
    out: dict = {}
    for key, value in pairs:
        if key in out:
            raise NovaError(f"Duplicate JSON key {key!r}.")
        if key in _FORBIDDEN:
            raise NovaError(f"Forbidden JSON key {key!r}.")
        out[key] = value
    return out


def _number(text: str) -> float:
    value = float(text)
    if not math.isfinite(value):
        raise NovaError(f"Non-finite number {text[:32]!r}.")
    return value

def _integer(text: str) -> int:
    value = int(text)
    try:
        finite = math.isfinite(float(value))
    except OverflowError:
        finite = False
    if not finite:
        raise NovaError(f"Non-finite integer {text[:32]!r}.")
    return value


def _keys(value: Any, expected: set, where: str) -> None:
    if not isinstance(value, dict):
        raise NovaError(f"{where} must be an object.")
    missing, extra = expected - value.keys(), value.keys() - expected
    if missing or extra:
        raise NovaError(f"{where}: missing fields {sorted(missing)}, unknown fields {sorted(extra)}.")


def _text(value: Any, where: str) -> None:
    if not isinstance(value, str) or not value:
        raise NovaError(f"{where} must be a non-empty string.")


def _depth(value: Any, where: str) -> None:
    """Check nesting with temporary memory proportional to depth, not container width."""
    stack = [(iter((value,)), 0)]
    while stack:
        iterator, depth = stack[-1]
        try:
            item = next(iterator)
        except StopIteration:
            stack.pop()
            continue
        if depth > MAX_DEPTH:
            raise NovaError(f"{where} is nested deeper than {MAX_DEPTH}.")
        if isinstance(item, dict):
            stack.append((iter(item.values()), depth + 1))
        elif isinstance(item, list):
            stack.append((iter(item), depth + 1))


def _preflight_json_tokens(text: str) -> None:
    """Bound JSON value/token count before json.loads constructs Python objects."""
    tokens = 0
    index = 0
    length = len(text)
    whitespace = " \t\r\n"
    delimiters = whitespace + ",:]}"

    while index < length:
        char = text[index]
        if char in delimiters:
            index += 1
            continue

        tokens += 1
        if char == '"':
            index += 1
            while index < length:
                current = text[index]
                if current == "\\":
                    # Skip the escaped character; malformed escapes remain json.loads' job.
                    index += 2
                elif current == '"':
                    index += 1
                    break
                else:
                    index += 1
        elif char in "[{":
            index += 1
        else:
            while index < length and text[index] not in delimiters:
                index += 1

        if tokens > MAX_JSON_TOKENS:
            raise NovaError(
                f"archive exceeds maximum JSON token count {MAX_JSON_TOKENS}."
            )


def _record(record: Any, where: str) -> None:
    _keys(record, _RECORD_KEYS, where)
    for key in _TEXT_KEYS:
        _text(record[key], f"{where}.{key}")
    if record["format"] != RECORD_FORMAT:
        raise NovaError(f"{where}.format must be {RECORD_FORMAT!r}.")
    for key in _STRING_LISTS:
        if not isinstance(record[key], list) or not all(isinstance(x, str) for x in record[key]):
            raise NovaError(f"{where}.{key} must be a list of strings.")
    for key in _JSON_KEYS:
        _depth(record[key], f"{where}.{key}")
    compact = json.dumps(record, ensure_ascii=False, separators=(",", ":"))
    if len(compact.encode("utf-8", "surrogatepass")) > MAX_RECORD_BYTES:
        raise NovaError(f"{where} exceeds {MAX_RECORD_BYTES} bytes.")


def read_archive(data: bytes) -> dict:
    """Parse and validate one archive. Raises ``NovaError``; never returns a partial result."""
    if type(data) is not bytes:
        raise NovaError("Archive input must be bytes.")
    if len(data) > MAX_ARCHIVE_BYTES:
        raise NovaError(f"Archive exceeds {MAX_ARCHIVE_BYTES} bytes.")
    try:
        text = data.decode("utf-8")
        _preflight_json_tokens(text)
        archive = json.loads(text, object_pairs_hook=_pairs,
                             parse_int=_integer, parse_float=_number,
                             parse_constant=_number)
    except NovaError:
        raise
    except (ValueError, RecursionError) as exc:
        raise NovaError(f"Not valid archive JSON: {type(exc).__name__}.") from None
    _keys(archive, _ARCHIVE_KEYS, "archive")
    if archive["format"] != ARCHIVE_FORMAT:
        raise NovaError(f"archive.format must be {ARCHIVE_FORMAT!r}.")
    if type(archive["formatVersion"]) is not int or archive["formatVersion"] != 1:
        raise NovaError("archive.formatVersion must be 1.")
    _text(archive["exportedAt"], "archive.exportedAt")
    _keys(archive["producer"], {"name", "repository", "adapter"}, "archive.producer")
    for key, value in archive["producer"].items():
        _text(value, f"archive.producer.{key}")
    _keys(archive["project"], {"id", "name"}, "archive.project")
    if type(archive["project"]["id"]) not in (str, int) or archive["project"]["id"] == "":
        raise NovaError("archive.project.id must be a non-empty string or an integer.")
    _text(archive["project"]["name"], "archive.project.name")
    _keys(archive["compatibility"], {"novaCoreGraph", "note"}, "archive.compatibility")
    if archive["compatibility"]["novaCoreGraph"] is not False:
        raise NovaError("archive.compatibility.novaCoreGraph must be false.")
    _text(archive["compatibility"]["note"], "archive.compatibility.note")
    records = archive["observations"]
    if not isinstance(records, list) or len(records) > MAX_RECORDS:
        raise NovaError(f"archive.observations must be a list of at most {MAX_RECORDS} records.")
    if type(archive["recordCount"]) is not int or archive["recordCount"] != len(records):
        raise NovaError("archive.recordCount does not match the number of observations.")
    seen: set = set()
    for index, record in enumerate(records):
        _record(record, f"observations[{index}]")
        if record["id"] in seen:
            raise NovaError(f"observations[{index}].id is duplicated.")
        seen.add(record["id"])
    return archive


def main(argv: list | None = None) -> int:
    parser = argparse.ArgumentParser(prog="nova-obs", description="Validate a NOVA-OBS archive.")
    parser.add_argument("path")
    args = parser.parse_args(argv)
    try:
        with open(args.path, "rb") as handle:
            data = handle.read(MAX_ARCHIVE_BYTES + 1)
        archive = read_archive(data)
    except (OSError, NovaError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(json.dumps({"valid": True, "records": archive["recordCount"],
                      "sha256": hashlib.sha256(data).hexdigest()}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
