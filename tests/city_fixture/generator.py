# SPDX-License-Identifier: Apache-2.0
# Copyright (c) The CivicSuite Authors
"""Build the two Townlight test cities described in docs/full-city/test-cities.md.

The generator makes start data and events. It computes no expected result. It
reads the specification file directly so that every stable ID and canary in the
specification is present in the output, then writes plain JSON files with a
SHA-256 manifest. The same seed and the same specification produce the same
bytes on a second run.

Two sets are built:

* ``ci``    -- a small, committed set: City 2 in full plus a reduced City 1
               with three funds, two utility accounts, one seed parcel and the
               full canary set.
* ``scale`` -- a separate set: City 1 in full plus generated filler of 10,000
               utility accounts, 25,000 parcels, 50,000 311 cases and a 50 MiB
               attachment packet. Its large files are never committed.

Usage:
    python tests/city_fixture/generator.py --set ci --out <dir>
    python tests/city_fixture/generator.py --set scale --out <dir>
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
from datetime import date, timedelta
from pathlib import Path

SEED = 20261130

REPO_ROOT = Path(__file__).resolve().parents[2]
SPEC_PATH = REPO_ROOT / "docs" / "full-city" / "test-cities.md"

BULLET_RE = re.compile(r"^\s*-\s+`([^`]+)`\s*=\s*(.*)$")
CANARY_RE = re.compile(r"CANARY-C[12]-[A-Z]+-[A-Z0-9]{6}")
TOKEN_RE = re.compile(r"(?<![A-Za-z0-9-])[A-Z][A-Z0-9]+(?:-[A-Z0-9]+)+(?![A-Za-z0-9-])")

CITY2_PAT = re.compile(r"TC2-|(?:^|-)C2(?:-|$)|CANARY-C2|E2E-C2")
CITY1_PAT = re.compile(r"TC1-|(?:^|-)C1(?:-|$)|CANARY-C1|E2E-C1")

# City 1 is reduced to three funds and two utility accounts in the CI set.
CI_CITY1_DROP = frozenset(
    {
        "FND-C1-021",
        "FND-C1-022",
        "FND-C1-030",
        "FND-C1-040",
        "FND-C1-050",
        "FND-C1-060",
        "FND-C1-070",
        "FND-C1-080",
        "FND-C1-090",
        "FND-C1-100",
        "ACCT-C1-1003",
    }
)

# Where each canary string is planted. Targets are record or event IDs.
CANARY_PLANT = {
    "CAN-C1-PUBLIC": ("EVT-C1-0001",),
    "CAN-C1-INTERNAL": ("WO-C1-2028-0442",),
    "CAN-C1-PERSONNEL": ("EMP-C1-0311",),
    "CAN-C1-FINANCIAL": ("PO-C1-2028-0301",),
    "CAN-C1-COURT": ("ATT-C1-2027-0007", "TC1-CASE-2028-0516"),
    "CAN-C1-LEGAL": ("TC1-MTG-2027-04-13",),
    "CAN-C2-PUBLIC": ("EVT-C2-0002",),
    "CAN-C2-INTERNAL": ("WO-C2-2028-0120",),
    "CAN-C2-PERSONNEL": ("EMP-C2-0207",),
    "CAN-C2-FINANCIAL": ("PO-C2-2028-0114",),
    "CAN-C2-COURT": ("TC2-CASE-2028-0418",),
    "CAN-C2-LEGAL": ("ATT-C2-2027-0001",),
}

SCALE_ACCOUNTS = 10_000
SCALE_PARCELS = 25_000
SCALE_CASES_311 = 50_000
PACKET_BYTES = 50 * 1024 * 1024
PACKET_BLOCK = 64 * 1024


def classify(identifier: str) -> str:
    """Return 'city1', 'city2' or 'shared' for a stable ID."""
    if CITY2_PAT.search(identifier):
        return "city2"
    if CITY1_PAT.search(identifier):
        return "city1"
    return "shared"


def read_spec(path: Path = SPEC_PATH) -> str:
    return path.read_text(encoding="utf-8")


def parse_records(text: str) -> tuple[dict[str, str], list[str]]:
    """Parse every ``- `ID` = value`` bullet, keeping first definition order."""
    records: dict[str, str] = {}
    order: list[str] = []
    for line in text.splitlines():
        match = BULLET_RE.match(line)
        if not match:
            continue
        identifier = match.group(1).strip()
        value = match.group(2).strip()
        if identifier in records:
            continue
        records[identifier] = value
        order.append(identifier)
    return records, order


def extract_tokens(text: str) -> list[str]:
    """Every stable-ID-shaped token in the text, sorted and de-duplicated."""
    return sorted({m.group(0) for m in TOKEN_RE.finditer(text)})


def _canary_for(canary_id: str, value: str) -> str | None:
    match = CANARY_RE.search(value)
    return match.group(0) if match else None


def _dump_json(path: Path, obj: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")


def _dump_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for row in rows:
            handle.write(json.dumps(row, sort_keys=True, ensure_ascii=False))
            handle.write("\n")


def _city_files(
    out: Path,
    city: str,
    records: dict[str, str],
    order: list[str],
    drop: frozenset[str],
    plant: dict[str, list[str]],
    references: list[str],
) -> None:
    """Write records.json, events.json, canaries.json and references.json."""
    record_rows: list[dict] = []
    event_rows: list[dict] = []
    canary_rows: list[dict] = []

    for identifier in order:
        if identifier in drop:
            continue
        if classify(identifier) != city:
            continue
        value = records[identifier]
        if identifier.startswith("EVT-"):
            event_rows.append({"id": identifier, "value": value})
        elif identifier.startswith("CAN-"):
            canary = _canary_for(identifier, value)
            if canary is None:
                continue
            canary_rows.append(
                {
                    "id": identifier,
                    "canary": canary,
                    "class": canary.split("-")[2].lower(),
                    "definition": value,
                    "planted_in": plant.get(identifier, []),
                }
            )
        else:
            record_rows.append({"id": identifier, "value": value})

    by_id: dict[str, dict] = {row["id"]: row for row in record_rows}
    by_id.update({row["id"]: row for row in event_rows})
    for canary_id, targets in plant.items():
        canary = _canary_for(canary_id, records.get(canary_id, ""))
        if canary is None:
            continue
        for target in targets:
            row = by_id.get(target)
            if row is None:
                continue
            row.setdefault("canaries", []).append(canary)

    record_rows.sort(key=lambda row: row["id"])
    # Events keep the specification order, which is time order.

    city_dir = out / city
    _dump_json(city_dir / "records.json", record_rows)
    _dump_json(city_dir / "events.json", event_rows)
    _dump_json(city_dir / "canaries.json", sorted(canary_rows, key=lambda r: r["id"]))
    _dump_json(city_dir / "references.json", references)


def _packet_bytes(seed: int, size: int) -> bytes:
    """Deterministic pseudo-random bytes from a counter-mode SHA-256 stream."""
    import struct

    block = bytearray()
    counter = 0
    while len(block) < PACKET_BLOCK:
        block.extend(hashlib.sha256(struct.pack(">QI", seed, counter)).digest())
        counter += 1
    chunk = bytes(block[:PACKET_BLOCK])
    whole, remainder = divmod(size, len(chunk))
    return chunk * whole + chunk[:remainder]


def _write_scale_filler(out: Path) -> None:
    city1 = out / "city1" / "scale"
    start = date(2027, 1, 1)

    accounts = []
    for index in range(1, SCALE_ACCOUNTS + 1):
        accounts.append(
            {
                "id": f"SCALE-ACCT-C1-{index:06d}",
                "service_address": f"{1000 + index} Scale Street, Vista Verde",
                "class": "residential" if index % 3 else "commercial",
                "meter": f"SCALE-METER-C1-{index:06d}",
                "deposit_cents": 15000 if index % 3 else 40000,
                "rate": "RATE-C1-ELEC-RES" if index % 3 else "RATE-C1-ELEC-COM",
            }
        )
    _dump_jsonl(city1 / "accounts.jsonl", accounts)

    parcels = []
    for index in range(1, SCALE_PARCELS + 1):
        parcels.append(
            {
                "id": f"SCALE-PARCEL-C1-{index:06d}",
                "county": "AC" if index % 2 else "MC",
                "acres_hundredths": 1000 + (index % 9000),
                "zoning": ("R-1", "R-2", "C-1", "I-1")[index % 4],
                "owner": f"Scale Holdings {index:06d} LLC",
            }
        )
    _dump_jsonl(city1 / "parcels.jsonl", parcels)

    cases = []
    for index in range(1, SCALE_CASES_311 + 1):
        received = start + timedelta(days=index % 730)
        cases.append(
            {
                "id": f"SCALE-311-C1-{index:06d}",
                "received": received.isoformat(),
                "category": ("pothole", "streetlight", "sidewalk", "graffiti")[index % 4],
                "status": ("open", "assigned", "closed")[index % 3],
            }
        )
    _dump_jsonl(city1 / "cases_311.jsonl", cases)

    packet = city1 / "attachments" / "packet.bin"
    packet.parent.mkdir(parents=True, exist_ok=True)
    packet.write_bytes(_packet_bytes(SEED, PACKET_BYTES))


def _manifest(out: Path) -> str:
    entries = []
    for path in sorted(p for p in out.rglob("*") if p.is_file()):
        if path.name == "MANIFEST.sha256":
            continue
        rel = path.relative_to(out).as_posix()
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        entries.append(f"{digest}  {rel}")
    text = "\n".join(entries) + "\n"
    (out / "MANIFEST.sha256").write_text(text, encoding="utf-8", newline="\n")
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def build(set_name: str, out: Path, spec_path: Path = SPEC_PATH) -> str:
    """Build one fixture set at ``out`` and return its manifest SHA-256."""
    if set_name not in {"ci", "scale"}:
        raise ValueError(f"unknown set: {set_name}")

    text = read_spec(spec_path)
    records, order = parse_records(text)
    tokens = extract_tokens(text)

    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    ref_by_city: dict[str, list[str]] = {"city1": [], "city2": [], "shared": []}
    for token in tokens:
        if token in records:
            continue
        ref_by_city[classify(token)].append(token)

    plant: dict[str, list[str]] = {k: list(v) for k, v in CANARY_PLANT.items()}

    if set_name == "ci":
        city1_drop = CI_CITY1_DROP
    else:
        city1_drop = frozenset()

    _city_files(out, "city1", records, order, city1_drop, plant, ref_by_city["city1"])
    _city_files(out, "city2", records, order, frozenset(), plant, ref_by_city["city2"])

    shared_records = [
        {"id": i, "value": records[i]} for i in order if classify(i) == "shared"
    ]
    shared_records.sort(key=lambda row: row["id"])
    _dump_json(out / "shared" / "records.json", shared_records)
    _dump_json(out / "shared" / "references.json", ref_by_city["shared"])

    catalog = {
        "city1": [i for i in order if classify(i) == "city1"],
        "city2": [i for i in order if classify(i) == "city2"],
        "shared": [i for i in order if classify(i) == "shared"],
    }
    for city, ids in catalog.items():
        _dump_json(
            out / "catalog" / f"{city}.json",
            {"defined": sorted(ids), "references": ref_by_city[city]},
        )

    canaries = sorted({m.group(0) for m in CANARY_RE.finditer(text)})

    if set_name == "ci":
        parameters = {
            "city1": {
                "funds": 3,
                "utility_accounts": 2,
                "seed_parcels": 1,
                "canary_classes": 6,
            },
            "city2": {"canary_classes": 6},
        }
    else:
        parameters = {
            "city1": {
                "utility_accounts": SCALE_ACCOUNTS,
                "parcels": SCALE_PARCELS,
                "cases_311": SCALE_CASES_311,
                "attachment_packet_bytes": PACKET_BYTES,
                "concurrency_staff": 25,
            },
            "city2": {"concurrency_staff": 6},
        }

    fixture = {
        "fixture": set_name,
        "seed": SEED,
        "specification": "docs/full-city/test-cities.md",
        "cities": ["city1", "city2"],
        "contains_answer_key": False,
        "isolated": True,
        "canary_count": len(canaries),
        "parameters": parameters,
    }
    _dump_json(out / "fixture.json", fixture)

    if set_name == "scale":
        _write_scale_filler(out)

    return _manifest(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--set", dest="set_name", required=True, choices=["ci", "scale"])
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    digest = build(args.set_name, args.out)
    print(f"{args.set_name} {digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
