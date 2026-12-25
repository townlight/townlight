"""Records activation must accept the desktop's encrypted backups.

Phase 2 writes every backup file with AES-256-GCM (``TLENC002``, and chunked
``TLENC003``) and records
each file's plaintext size and SHA-256 in an authenticated
``backup-manifest.json``. The Records import used to compare the backup file's
raw bytes with the source, so a correctly preserved encrypted backup was
refused and ``activate-records`` exited 1.

Run with: python -m pytest desktop/runtime/python-services/tests/test_records_cutover_phase2.py -q
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
from pathlib import Path

# Records settings validate mounted secret files unless testing.
os.environ.setdefault("TESTING", "1")

import pytest

from townlight_runtime import records_import_store
from townlight_runtime.records_import_store import backup_matches_source, import_snapshot

SOURCE = json.dumps({
    "schema_version": 1,
    "records_requests": [],
    "meetings": [],
    "code_sources": [],
    "code_handoffs": [],
    "audit_entries": [],
}).encode()
SOURCE_SHA = hashlib.sha256(SOURCE).hexdigest()
RELATIVE = "Data/workflows/city-work.json"


def test_the_app_shows_the_note_that_the_records_service_writes():
    """The app holds these words itself, because no offer of a redacted copy has them."""
    from townlight_records.request_pile.released_before import SAME_COPY

    screen = Path(__file__).parents[3] / "src" / "records" / "pile-reuse-render.ts"
    assert f'const SAME_COPY = "{SAME_COPY}";' in screen.read_text(encoding="utf-8")


class ReachedDatabase(Exception):
    """The import passed its backup gate and tried to open its transaction."""


class StubSession:
    def in_transaction(self):
        return False

    def begin(self):
        raise ReachedDatabase


def make_profile(tmp_path: Path) -> tuple[Path, Path]:
    """Create a minimal native profile and its own plaintext city-work source."""
    profile = tmp_path / "profile"
    (profile / "Data" / "workflows").mkdir(parents=True)
    (profile / "Data" / "workflows" / "city-work.json").write_bytes(SOURCE)
    return profile, profile / "Data" / "workflows" / "city-work.json"


def make_encrypted_backup(tmp_path: Path, *, size: int | None = None,
                          sha256: str | None = None,
                          magic: bytes | None = None) -> Path:
    backup = tmp_path / "backup"
    (backup / "Data" / "workflows").mkdir(parents=True)
    (backup / "README.txt").write_text("Townlight Backup\n", encoding="utf-8")
    path = backup / "Data" / "workflows" / "city-work.json"
    # Format 3 layout: magic + 12-byte nonce + ciphertext.
    path.write_bytes((magic or records_import_store.BACKUP_FILE_MAGICS[0])
                     + b"\x00" * 12 + b"ciphertext")
    (backup / "backup-manifest.json").write_text(json.dumps({
        "schema_version": 1,
        "version": 3,
        "key_id": "0" * 16,
        "manifest_mac": "0" * 64,
        "kind": "pre-records-migration",
        "created_unix_seconds": 0,
        "source_root": str(tmp_path),
        "data_source": str(tmp_path),
        "config_source": str(tmp_path),
        "backup_root": str(backup),
        "contains_data": True,
        "contains_config": True,
        "file_count": 1,
        "files": [{
            "path": RELATIVE,
            "size_bytes": len(SOURCE) if size is None else size,
            "sha256": SOURCE_SHA if sha256 is None else sha256,
        }],
        "skipped_files": [],
    }), encoding="utf-8")
    return path


def test_plaintext_backup_still_matches(tmp_path):
    backup = _write(tmp_path / "backup" / RELATIVE, SOURCE)
    assert backup_matches_source(backup, SOURCE, SOURCE_SHA)


def test_encrypted_backup_matches_through_the_manifest(tmp_path):
    assert backup_matches_source(make_encrypted_backup(tmp_path), SOURCE, SOURCE_SHA)


def test_chunked_encrypted_backup_matches_through_the_manifest(tmp_path):
    assert backup_matches_source(
        make_encrypted_backup(tmp_path, magic=records_import_store.BACKUP_FILE_MAGICS[1]),
        SOURCE, SOURCE_SHA)


def test_backup_with_another_header_is_refused(tmp_path):
    assert not backup_matches_source(
        make_encrypted_backup(tmp_path, magic=b"TLENC999"), SOURCE, SOURCE_SHA)


def test_encrypted_backup_with_changed_hash_is_refused(tmp_path):
    assert not backup_matches_source(
        make_encrypted_backup(tmp_path, sha256="0" * 64), SOURCE, SOURCE_SHA)


def test_encrypted_backup_with_changed_size_is_refused(tmp_path):
    assert not backup_matches_source(
        make_encrypted_backup(tmp_path, size=len(SOURCE) + 1), SOURCE, SOURCE_SHA)


def test_encrypted_backup_without_manifest_is_refused(tmp_path):
    path = make_encrypted_backup(tmp_path)
    (tmp_path / "backup" / "backup-manifest.json").unlink()
    assert not backup_matches_source(path, SOURCE, SOURCE_SHA)


def test_import_snapshot_accepts_a_preserved_encrypted_backup(tmp_path):
    profile, _ = make_profile(tmp_path)
    backup = make_encrypted_backup(tmp_path)
    with pytest.raises(ReachedDatabase):
        asyncio.run(import_snapshot(StubSession(), profile, SOURCE_SHA, backup, "actor"))


def test_import_snapshot_still_refuses_a_changed_encrypted_backup(tmp_path):
    profile, _ = make_profile(tmp_path)
    backup = make_encrypted_backup(tmp_path, sha256="0" * 64)
    with pytest.raises(ValueError, match="verified backup changed"):
        asyncio.run(import_snapshot(StubSession(), profile, SOURCE_SHA, backup, "actor"))


def _write(path: Path, content: bytes) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return path
