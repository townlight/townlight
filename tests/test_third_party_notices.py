"""Contract test for the third-party notices that ship with the Windows payload.

Run it against an extracted MSI payload:

    TOWNLIGHT_PAYLOAD="C:/path/to/PFiles/Townlight/_up_/runtime/payload" \
        python -m pytest tests/test_third_party_notices.py

Without ``TOWNLIGHT_PAYLOAD`` the test skips, so CI jobs that do not build a
payload stay green.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
NOTICE = REPO / "desktop/runtime/THIRD-PARTY-NOTICES.md"
PAYLOAD_ENV = "TOWNLIGHT_PAYLOAD"
PAYLOAD_ENV_ALT = "TOWNLIGHT_PAYLOAD_ROOT"
FIRST_PARTY = ("townlight", "civic")

# (id, version, license, marker relative to the payload root)
NATIVE = [
    ("postgresql", "17.10-2", "PostgreSQL", "postgres/bin/postgres.exe"),
    ("pgvector", "0.8.2", "PostgreSQL", "postgres/share/extension/vector.control"),
    ("postgis", "3.6.2", "GPL-2.0-or-later", "postgres/share/extension/postgis.control"),
    ("ollama", "0.30.10", "MIT", "ollama/ollama.exe"),
    ("cpython", "3.13.5", "PSF-2.0", "python/python.exe"),
    ("cpython-station", "3.12.16", "PSF-2.0", "station/media-runtime/python.exe"),
    ("ffmpeg-station", "N-128227-g4811625b5f", "LGPL-3.0-or-later", "station/bin/ffmpeg.exe"),
    ("gstreamer", "1.28.5", "LGPL-2.1-or-later",
     "station/media-runtime/dependencies/gstreamer/bin/gstreamer-1.0-0.dll"),
    ("gstreamer-dependencies", "",
     "LGPL-2.1-or-later OR Apache-2.0 OR BSD-2-Clause OR BSD-3-Clause OR MPL-2.0 OR MIT",
     "station/media-runtime/dependencies/gstreamer/LICENSE-BOM.md"),
    ("tesseract", "5.5.4", "Apache-2.0", "station/media-runtime/OCR/tesseract.exe"),
    ("leptonica", "1.87.0", "BSD-2-Clause", "station/media-runtime/OCR/LICENSES/leptonica.txt"),
    ("tessdata-fast-eng", "87416418657359cb625c412a48b6e1d6d41c29bd", "Apache-2.0",
     "station/media-runtime/OCR/tessdata/eng.traineddata"),
    ("cactus-needle", "3.1.0", "Apache-2.0",
     "python/inspections/whistle/windows-x86_64/needle.exe"),
    ("cactus-whistle", "3.1.0", "Apache-2.0", "python/inspections/whistle/whistle.cact"),
    ("ctranslate2", "4.8.1", "MIT",
     "station/media-runtime/THIRD-PARTY-LICENSES/CTranslate2-MIT.txt"),
    ("tokenizers", "0.23.1", "Apache-2.0",
     "station/media-runtime/THIRD-PARTY-LICENSES/Tokenizers-Apache-2.0.txt"),
    ("flatbuffers", "25.12.19", "Apache-2.0",
     "station/media-runtime/THIRD-PARTY-LICENSES/FlatBuffers-Apache-2.0.txt"),
    ("openssl", "3.5.9", "Apache-2.0",
     "station/media-runtime/dependencies/gstreamer/bin/libcrypto-3-x64.dll"),
    ("microsoft-vc-runtime", "14.50.35719.0", "LicenseRef-Microsoft-VCRedist",
     "station/media-runtime/msvcp140.dll"),
    ("zlib", "1.3.2.1", "Zlib",
     "station/media-runtime/dependencies/gstreamer/bin/z-1.dll"),
    ("libffi", "", "MIT", "station/media-runtime/runtime-licenses/libffi.txt"),
    ("sqlite", "3.54.1", "Public domain",
     "station/media-runtime/dependencies/gstreamer/bin/sqlite3-0.dll"),
    ("bzip2", "1.0.6", "bzip2-1.0.6",
     "station/media-runtime/dependencies/gstreamer/bin/bz2.dll"),
    ("xz", "", "0BSD", "station/media-runtime/runtime-licenses/xz-0BSD.txt"),
    ("expat", "2.10.0", "MIT",
     "station/media-runtime/dependencies/gstreamer/bin/libexpat.dll"),
    ("mpdecimal", "", "BSD-2-Clause", "station/media-runtime/runtime-licenses/mpdecimal.txt"),
]

FONTS = [
    ("NotoSans-Regular.ttf", "python/Lib/site-packages/townlight_runtime/NotoSans-Regular.ttf"),
    ("NotoSansCJKsc-Regular.ttf",
     "python/Lib/site-packages/townlight_runtime/NotoSansCJKsc-Regular.ttf"),
    ("Vera.ttf", "python/Lib/site-packages/reportlab/fonts/Vera.ttf"),
    ("VeraBd.ttf", "python/Lib/site-packages/reportlab/fonts/VeraBd.ttf"),
    ("VeraBI.ttf", "python/Lib/site-packages/reportlab/fonts/VeraBI.ttf"),
    ("VeraIt.ttf", "python/Lib/site-packages/reportlab/fonts/VeraIt.ttf"),
]


def _resolve_payload() -> Path:
    raw = os.environ.get(PAYLOAD_ENV) or os.environ.get(PAYLOAD_ENV_ALT)
    if not raw:
        pytest.skip(
            f"{PAYLOAD_ENV} is not set; set it to the extracted MSI payload folder "
            "to run the third-party notice check"
        )
    root = Path(raw)
    if not root.is_dir():
        pytest.fail(f"{PAYLOAD_ENV} does not point at a directory: {root}")
    candidates = [
        root,
        root / "PFiles/Townlight/_up_/runtime/payload",
        root / "runtime/payload",
        root / "_up_/runtime/payload",
    ]
    for candidate in candidates:
        if (candidate / "python/Lib/site-packages").is_dir():
            return candidate
    for candidate in root.glob("*/PFiles/Townlight/_up_/runtime/payload"):
        if (candidate / "python/Lib/site-packages").is_dir():
            return candidate
    pytest.fail(f"no runtime payload with python/Lib/site-packages under {root}")


@pytest.fixture(scope="session")
def payload() -> Path:
    return _resolve_payload()


def _metadata_fields(dist_info: Path) -> tuple[str, str, str, list[str]]:
    meta = dist_info / "METADATA"
    if not meta.is_file():
        return "", "", "", []
    text = meta.read_text(encoding="utf-8", errors="replace")

    def get(pattern: str) -> str:
        m = re.search(pattern, text, re.M)
        return m.group(1).strip() if m else ""

    return (
        get(r"^Name:\s*(.+)$"),
        get(r"^Version:\s*(.+)$"),
        get(r"^License-Expression:\s*(.+)$") or get(r"^License:\s*(.+)$"),
        re.findall(r"^Classifier:\s*License\s*::\s*(.+)$", text, re.M),
    )


def _python_entries(payload: Path) -> dict[str, str]:
    entries: dict[str, str] = {}
    for dirpath, dirnames, _ in os.walk(payload):
        if not dirpath.replace(os.sep, "/").endswith("site-packages"):
            continue
        for dirname in sorted(dirnames):
            if not dirname.endswith(".dist-info"):
                continue
            name, version, license_text, classifiers = _metadata_fields(Path(dirpath) / dirname)
            name = name or dirname.rsplit("-", 1)[0]
            if name.lower().startswith(FIRST_PARTY):
                continue
            ident = f"python:{name.lower()}=={version}"
            entries[ident] = " ".join([license_text, *classifiers])
    return entries


def _payload_versions(payload: Path) -> dict[str, str]:
    """Read the versions the payload itself records, so drift changes the id."""
    versions: dict[str, str] = {}
    lock = payload / "runtime-payload-lock.json"
    if lock.is_file():
        data = json.loads(lock.read_text(encoding="utf-8-sig"))
        match = re.search(r"postgresql-(\d+\.\d+-\d+)-windows",
                          data.get("postgres", {}).get("url", ""))
        if match:
            versions["postgresql"] = match.group(1)
        tag = data.get("pgvector", {}).get("tag", "").lstrip("v")
        if tag:
            versions["pgvector"] = tag
        ollama = data.get("ollama", {}).get("version", "").lstrip("v")
        if ollama:
            versions["ollama"] = ollama
        match = re.search(r"python-(\d+\.\d+\.\d+)-embed",
                          data.get("python", {}).get("url", ""))
        if match:
            versions["cpython"] = match.group(1)
        for item in data.get("postgis", []):
            if isinstance(item, dict) and item.get("version"):
                versions["postgis"] = item["version"]
    provenance = payload / "station/media-runtime/python-runtime-provenance.json"
    if provenance.is_file():
        data = json.loads(provenance.read_text(encoding="utf-8-sig"))
        if data.get("version"):
            versions["cpython-station"] = data["version"]
    for ident, control in (("postgis", "postgres/share/extension/postgis.control"),
                           ("pgvector", "postgres/share/extension/vector.control")):
        path = payload / control
        if path.is_file():
            match = re.search(r"default_version\s*=\s*'([^']+)'", path.read_text(encoding="utf-8"))
            if match:
                versions[ident] = match.group(1)
    return versions


def _native_entries(payload: Path) -> dict[str, str]:
    entries = {}
    versions = _payload_versions(payload)
    for ident, version, license_text, marker in NATIVE:
        if (payload / marker).exists():
            version = versions.get(ident, version)
            full = f"{ident}=={version}" if version else ident
            entries[f"native:{full}"] = license_text
    return entries


def _font_entries(payload: Path) -> dict[str, str]:
    return {f"font:{name}": "font" for name, marker in FONTS if (payload / marker).exists()}


def _model_entries(payload: Path) -> dict[str, str]:
    entries = {}
    manifest = payload / "station/media-runtime/app-payload-manifest.json"
    if manifest.is_file():
        data = json.loads(manifest.read_text(encoding="utf-8-sig"))
        caption = data.get("caption_pack") or {}
        if caption.get("model_directory"):
            entries["model:faster-whisper-large-v3"] = "MIT"
        whistle = data.get("whistle_engine") or {}
        if whistle.get("distribution") and (payload / "python/inspections/whistle/whistle.cact").exists():
            entries["model:cactus-whistle"] = whistle.get("license", "Apache-2.0")
    elif (payload / "python/inspections/whistle/whistle.cact").exists():
        entries["model:cactus-whistle"] = "Apache-2.0"
    return entries


def _npm_entries(repo: Path) -> dict[str, str]:
    data = json.loads((repo / "desktop/package-lock.json").read_text(encoding="utf-8"))
    entries = {}
    for key, value in data["packages"].items():
        if not key:
            continue
        name = key.split("node_modules/")[-1]
        entries[f"npm:{name.lower()}=={value.get('version', '')}"] = value.get("license", "")
    return entries


def _rust_entries(repo: Path) -> dict[str, str]:
    text = (repo / "desktop/src-tauri/Cargo.lock").read_text(encoding="utf-8")
    entries = {}
    for block in text.split("[[package]]")[1:]:
        name = re.search(r'^name = "(.+)"$', block, re.M)
        version = re.search(r'^version = "(.+)"$', block, re.M)
        source = re.search(r'^source = "(.+)"$', block, re.M)
        if name and version and source:
            entries[f"rust:{name.group(1).lower()}=={version.group(1)}"] = ""
    return entries


def _manifest_entries() -> dict[str, str]:
    text = NOTICE.read_text(encoding="utf-8")
    blocks = re.findall(
        r"<!-- BEGIN TOWNLIGHT \w+ MANIFEST -->(.*?)<!-- END TOWNLIGHT \w+ MANIFEST -->",
        text,
        re.S,
    )
    assert blocks, "THIRD-PARTY-NOTICES.md has no machine-readable manifest block"
    entries = {}
    for body in blocks:
        for line in body.splitlines():
            match = re.match(r"^- (\S+) \| (.+)$", line.strip())
            if match:
                entries[match.group(1)] = match.group(2).strip()
    return entries


def _is_gpl(license_text: str) -> bool:
    # LGPL is a separate, allowed family; only GPL and AGPL are prohibited.
    stripped = license_text.replace("LGPL", "")
    return re.search(r"(?<![A-Za-z])A?GPL", stripped) is not None


def test_payload_manifest_covers_every_shipped_package(payload: Path) -> None:
    expected = {}
    expected.update(_python_entries(payload))
    expected.update(_native_entries(payload))
    expected.update(_font_entries(payload))
    expected.update(_model_entries(payload))
    expected.update(_npm_entries(REPO))
    expected.update(_rust_entries(REPO))

    actual = _manifest_entries()

    missing = sorted(set(expected) - set(actual))
    extra = sorted(set(actual) - set(expected))
    assert not missing, "shipped packages missing from THIRD-PARTY-NOTICES.md: " + ", ".join(missing)
    assert not extra, "notice lists packages that the payload/locks do not ship: " + ", ".join(extra)
    assert len(actual) == len(expected)


def test_no_gpl_or_agpl_except_postgis(payload: Path) -> None:
    manifest = _manifest_entries()
    assert "native:postgis==3.6.2" in manifest
    assert "GPL" in manifest["native:postgis==3.6.2"]

    prohibited = {
        ident: license_text
        for ident, license_text in manifest.items()
        if _is_gpl(license_text) and ident != "native:postgis==3.6.2"
    }
    assert not prohibited, f"GPL/AGPL components other than PostGIS: {prohibited}"

    python_gpl = {
        ident: license_text
        for ident, license_text in _python_entries(payload).items()
        if _is_gpl(license_text)
    }
    assert not python_gpl, f"Python packages under GPL/AGPL: {python_gpl}"

    npm_gpl = {
        ident: license_text
        for ident, license_text in _npm_entries(REPO).items()
        if _is_gpl(license_text)
    }
    assert not npm_gpl, f"npm packages under GPL/AGPL: {npm_gpl}"

    notice_text = NOTICE.read_text(encoding="utf-8")
    assert "## Source offer for PostGIS" in notice_text


def test_payload_count_in_notice_matches_payload(payload: Path) -> None:
    derived = {}
    derived.update(_python_entries(payload))
    derived.update(_native_entries(payload))
    derived.update(_font_entries(payload))
    derived.update(_model_entries(payload))
    manifest = _manifest_entries()
    in_notice = {ident for ident in manifest if ident.split(":", 1)[0] in {"python", "native", "font", "model"}}
    assert len(in_notice) == len(derived)
    text = NOTICE.read_text(encoding="utf-8")
    assert f"Payload package count: {len(derived)}" in text
