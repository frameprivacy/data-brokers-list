#!/usr/bin/env python3
"""Check opt-outs.csv against the v3 and v4 profiles and the category tables.

Does not fetch pages and does not submit forms. Exit code 1 on any error.
"""

from __future__ import annotations

import sys
from pathlib import Path

_here = Path(__file__).resolve().parent
_scripts = _here if (_here / "bootstrap_path.py").exists() else _here.parent
if str(_scripts) not in sys.path:
    sys.path.insert(0, str(_scripts))
import bootstrap_path

bootstrap_path.install()

import csv
import json
import re
from collections import Counter

from jsonschema import Draft202012Validator

from catalog import CATEGORIES, CATALOG_COLUMNS, ROOT, assign_ids, load_catalog

URL_RE = re.compile(r"^https?://[^\s/]+(?:/[^\s]*)?$")
SOURCE_VALUES = {"persprotect", "markup", "cppa", "manual"}
MD_FILES = {
    "people-search": ROOT / "brokers" / "people-search.md",
    "background-checks": ROOT / "brokers" / "background-checks.md",
    "marketing": ROOT / "brokers" / "marketing.md",
    "credit-financial": ROOT / "brokers" / "credit-financial.md",
    "public-records": ROOT / "brokers" / "public-records.md",
    "other": ROOT / "brokers" / "other.md",
}
ROW_RE = re.compile(r"^\| (.+?) \| (https?://\S+) \|")


def fail(errors: list[str], message: str) -> None:
    errors.append(message)


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def pins() -> dict[tuple[str, str], str]:
    found: dict[tuple[str, str], str] = {}
    path = ROOT / "data" / "v1" / "catalog-ids.csv"
    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            key = (row["name"], row["url"])
            if key in found and found[key] != row["id"]:
                raise ValueError(f"pin {key} maps to both {found[key]} and {row['id']}")
            found[key] = row["id"]
    return found


def markdown_rows(path: Path) -> list[tuple[str, str]]:
    found = []
    for line in path.read_text(encoding="utf-8").splitlines():
        match = ROW_RE.match(line)
        if not match or match.group(1) == "Broker":
            continue
        found.append((match.group(1).replace("\\|", "|"), match.group(2)))
    return found


def check_profile(errors: list[str], label: str, brokers: dict, rows: list[dict]) -> None:
    by_id = {row["id"]: row for row in rows}
    if set(brokers) != set(by_id):
        missing = sorted(set(by_id) - set(brokers))[:8]
        extra = sorted(set(brokers) - set(by_id))[:8]
        fail(errors, f"{label} ids differ. missing {missing} extra {extra}")
        return
    for row in rows:
        record = brokers[row["id"]]
        removal = record.get("removal") or {}
        if record.get("name") != row["name"]:
            fail(errors, f"{label} {row['id']} name {record.get('name')!r}")
        if record.get("domain") != row["domain"]:
            fail(errors, f"{label} {row['id']} domain {record.get('domain')!r}")
        if record.get("category") != row["category"]:
            fail(errors, f"{label} {row['id']} category {record.get('category')!r}")
        if removal.get("url") != row["url"]:
            fail(errors, f"{label} {row['id']} removal url {removal.get('url')!r}")
        if row["http_status"].isdigit() and removal.get("http_status") != int(row["http_status"]):
            fail(
                errors,
                f"{label} {row['id']} http_status {removal.get('http_status')!r} != {row['http_status']}",
            )


def main() -> int:
    errors: list[str] = []
    rows = assign_ids(load_catalog())
    domains = [row["domain"] for row in rows]
    if len(domains) != len(set(domains)):
        dupes = [domain for domain, count in Counter(domains).items() if count > 1]
        fail(errors, f"duplicate domains: {dupes[:8]}")

    pinned = pins()
    for row in rows:
        key = (row["name"], row["url"])
        if pinned.get(key) != row["id"]:
            fail(errors, f"pin for {row['name']!r} is {pinned.get(key)!r}, assigned id is {row['id']}")
        if row["category"] not in CATEGORIES:
            fail(errors, f"{row['id']} bad category {row['category']}")
        if not URL_RE.match(row["url"]):
            fail(errors, f"{row['id']} bad url {row['url']}")
        if row["http_status"] and not row["http_status"].isdigit():
            fail(errors, f"{row['id']} http_status {row['http_status']!r}")
        sources = [part for part in row["sources"].split(";") if part]
        if not sources or any(part not in SOURCE_VALUES for part in sources):
            fail(errors, f"{row['id']} sources {row['sources']!r}")
        if not row["name"].strip() or not row["domain"].strip():
            fail(errors, f"{row['id']} empty name or domain")

    removed_path = ROOT / "data" / "removed-brokers.csv"
    with removed_path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != CATALOG_COLUMNS + ["reason"]:
            fail(errors, f"removed-brokers columns {reader.fieldnames}")
        for removed in reader:
            if not (removed.get("reason") or "").strip():
                fail(errors, f"removed broker {removed.get('name')} has no reason")
            if not URL_RE.match(removed.get("url") or ""):
                fail(errors, f"removed broker {removed.get('name')} has a bad url")

    v4 = load_json(ROOT / "data" / "v4" / "brokers.json")
    v3 = load_json(ROOT / "data" / "v3" / "brokers.json")
    if v4.get("broker_count") != len(rows) or len(v4.get("brokers") or {}) != len(rows):
        fail(errors, f"v4 broker_count {v4.get('broker_count')} != {len(rows)}")
    if v3.get("broker_count") != len(rows) or len(v3.get("brokers") or {}) != len(rows):
        fail(errors, f"v3 broker_count {v3.get('broker_count')} != {len(rows)}")
    check_profile(errors, "v4", v4.get("brokers") or {}, rows)
    check_profile(errors, "v3", v3.get("brokers") or {}, rows)

    for label, path, document in (
        ("v4", ROOT / "data" / "schema" / "broker-v4.schema.json", v4),
        ("v3", ROOT / "data" / "schema" / "broker-v3.schema.json", v3),
    ):
        validator = Draft202012Validator(load_json(path))
        for issue in validator.iter_errors(document):
            where = ".".join(str(part) for part in issue.absolute_path) or "<root>"
            fail(errors, f"{label} schema {where}: {issue.message}")
            if len(errors) > 30:
                break

    for category, path in MD_FILES.items():
        members = [row for row in rows if row["category"] == category]
        listed = markdown_rows(path)
        expected = sorted(((row["name"], row["url"]) for row in members), key=lambda item: item[0].lower())
        if listed != expected:
            fail(
                errors,
                f"{path.name} has {len(listed)} rows, catalog has {len(expected)}",
            )
        header = path.read_text(encoding="utf-8")
        if f"{len(members)} entries." not in header:
            fail(errors, f"{path.name} entry count line does not say {len(members)}")

    if errors:
        for message in errors[:40]:
            print(message)
        print(f"{len(errors)} errors")
        return 1
    print(f"catalog ok: {len(rows)} rows, v3 and v4 agree")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
