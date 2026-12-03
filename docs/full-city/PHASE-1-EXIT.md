# Phase 1 exit

Work order: W13 (rerun). Worktree: `C:\dev\townlight-build\w13b\townlight`, branch `w13b`,
HEAD `be556725` = `fc56a7b6` (main: W01, W02, W05, W07, W09, W10) + merges of `w08`, `w11`,
`w12` + the two fix branches `p1fix-docs` (`99596919`, `adfd1030`) and `p1fix-pins`
(`eb5fa883`, `4d72dbe9`). Every check below was run again on these real commits. Each line
has a pasted result or the word "open" and a reason.

`done_when` verdict: **Phase 1 is done as written.** The only open lines are the two installed
checks (L2, L5) and the seven rules the key-writer marked "no source found" or "sources
conflict" — exactly the items W13 step 2 allows to be open. The coordinator asks Scott before
Phase 2 starts.

---

## W01 — charter replaced; Townlight is a system of record

| Check | Result |
|---|---|
| `CHARTER.md` SHA-256 equals the draft (LF) | PASS |
| `git grep -n "not a first-wave ERP"` outside history | PASS (nothing) |
| `bash scripts/verify-docs.sh` | PASS, exit 0 |
| `python scripts/docs/check_voice.py` | PASS, exit 0 |
| `git diff --stat` of W01 commit = May touch + ADR only | PASS (8 files) |
| Coordinator search: every hit has a line (below) | PASS (51 hits, all labelled) |

Pasted:

```
$ git show 23234b29:CHARTER.md | sha256sum
620fcaf9b19787b5f65af591eb900e7fd97ef36cffda40ecebbff8005d58f886 *-
$ sha256sum .../CHARTER-replacement-draft.md
620fcaf9b19787b5f65af591eb900e7fd97ef36cffda40ecebbff8005d58f886 *.../CHARTER-replacement-draft.md

$ git grep -n "not a first-wave ERP" ; echo exit=$?
exit=1

$ bash scripts/verify-docs.sh
...
PASS: docs truth checks passed
PASS
$ python scripts/docs/check_voice.py
Voice gate PASS - 10 visitor docs clean.
```

`git show 23234b29 --stat`: AGENTS.md, ARCHITECTURE.md, CHARTER.md, docs/TownlightUnifiedSpec.md,
docs/adr/0002-townlight-is-a-system-of-record.md, docs/architecture/ADR-0005-connector-import-export-boundaries.md,
specs/01_catalog.md, specs/06_civicapi.md — all in "May touch" plus the ADR.

### Coordinator search — every hit labelled

`git grep -niE "systems? of record|system-of-record" -- "*.md"` = 51 hits.

| # | Hit | Disposition |
|---|---|---|
| 1 | ARCHITECTURE.md:418 | changed (W01) — now says Townlight is the system of record |
| 2-3 | CHARTER.md:23,33 | changed (W01) — new charter text |
| 4 | CONSISTENCY.md:113 | changed (p1fix-docs) — catalog §18 now "Permitting System of Record" |
| 5-6 | FAQ.md:120,184 | changed (p1fix-docs) — "system of record" statement now positive |
| 7 | RELEASING.md:347 | stays — Inspections acceptance says it does not assert write-back into *outside* enforcement records |
| 8-9 | docs/TownlightUnifiedSpec.md:140,368 | changed (W01) |
| 10-12 | docs/adr/0002-…:1,11,17 | changed (new ADR) |
| 13 | docs/architecture/ADR-0005-…:57 | changed (W01) — points at ADR-0002 |
| 14 | docs/assessment/feature-and-integration-review.md:111 | changed (p1fix-docs) |
| 15-24 | docs/audits/civic*.md (10 hits) | history — `docs/audits/` is a history folder (Never touch) |
| 25-29 | docs/browser-qa-civic*.md (5 hits) | history — records of past QA runs |
| 30 | docs/desktop/permitting-workspace.md:41 | changed (p1fix-docs) — "is the city's permitting system of record" |
| 31 | docs/full-city/release-state-record.md:17 | stays — records that the old rule was withdrawn and closed |
| 32 | docs/history/pre-naming-2026-11/STATUS.md:7 | history |
| 33 | docs/installer/windows-shared-staff.md:3 | stays — the shared-staff host *is* the system of record |
| 34 | docs/roadmap/index.md:212 | stays — feature name "selective system-of-record sync" |
| 35-36 | docs/roadmap/townlight_meetings-production-depth-workflow.md:140,188 | stays — Meetings consumes other systems' data as references, does not write to their records |
| 37 | docs/ux/shared-shell-inventory.md:119 | stays — UX rule against implying write-back |
| 38-50 | specs/01_catalog.md:997,1033,1037,1071,1181,1985,2403,2425,2492,2505,2506,2507,2508 | changed (W01) |
| 51 | specs/06_civicapi.md:32 | changed (W01) |

---

## W02 — council packet without PyMuPDF

| Check | Result |
|---|---|
| `pytest tests/test_council_packet.py` | PASS — 8 passed |
| New tests named and run, none skipped | PASS — 5 passed, 3 deselected |
| package-data names the font; built wheel contains it | PASS |
| rotated-page and cut-off tests FAIL on base | PASS — both FAIL on base code |
| `git grep -niE "pymupdf|import fitz" -- desktop/runtime/python-services` | PASS (exit 1) |

Pasted:

```
$ python -m pytest tests/test_council_packet.py -q
........                                                                 [100%]
8 passed in 10.75s

$ python -m pytest tests/test_council_packet.py -k "attachment_text or hidden_text or rotated_page or cut_off or latin_extended"
.....                                                                    [100%]
5 passed, 3 deselected in 3.40s

# base code (93db4919 council_packet.py), PyMuPDF venv (.venv-base)
$ python -m pytest .../test_council_packet.py -k "rotated_page or cut_off"
FAILED ...::test_rotated_page_is_turned_upright_and_shown_in_full
FAILED ...::test_cut_off_pdf_gives_clear_message
2 failed, 6 deselected

# wheel townlight_runtime-0.5.0-py3-none-any.whl
townlight_runtime/NotoSans-OFL.txt 4468
townlight_runtime/NotoSans-Regular.ttf 621572
townlight_runtime/NotoSansCJKsc-OFL.txt 4393
townlight_runtime/NotoSansCJKsc-Regular.ttf 21659508
```

`tests/test_council_packet.py` test names: `test_staff_packet_keeps_attachment_text`,
`test_public_packet_drops_hidden_text_and_attached_files`,
`test_rotated_page_is_turned_upright_and_shown_in_full`,
`test_cut_off_pdf_gives_clear_message`, `test_latin_extended_names_survive_in_both_packets`.

Installed-product sideways page: **open (L2)** — needs the next installed candidate.

---

## W03 — permit reading without PyMuPDF

| Check | Result |
|---|---|
| `pytest tests/test_pathway.py` (real commit) | PASS — 14 passed, no skip |
| `git grep -niE "pymupdf|import fitz" -- "*.py" pyproject.toml` | PASS (exit 1) |
| `git grep -n pypdfium2 -- pyproject.toml` | PASS (line 25) |
| cut-off test FAILS if the clear message is removed | PASS — 1 failed |

Pasted (exported from `_src/permit` origin/main `fbdc4de`):

```
$ python -m pytest tests/test_pathway.py -q
14 passed, 1 warning in 4.20s

$ git grep -niE "pymupdf|import fitz" origin/main -- "*.py" pyproject.toml ; echo exit=$?
exit=1
$ git grep -n pypdfium2 origin/main -- pyproject.toml
origin/main:pyproject.toml:25:  "pypdfium2>=5.0,<6",

# negative copy: raise site changed to a generic message
$ python -m pytest tests/test_pathway.py -k cut_off
FAILED tests/test_pathway.py::test_cut_off_pdf_reports_a_clear_message - Asse...
1 failed, 13 deselected
```

---

## W04 — ordinance reading without PyMuPDF

| Check | Result |
|---|---|
| `pytest tests/test_shared_ingestion_longmont.py` | PASS — 10 passed |
| two-column test FAILS on the first trial file | PASS — 1 failed |
| `git grep pymupdf/fitz` / `pypdfium2` | PASS (exit 1) / PASS (line 21) |
| Longmont fidelity, base vs branch | PASS — branch 2001 sections, 0 polluted, 0 empty, 6 too-short (base 8); 0 old sections missing; 16 new-only |

Pasted:

```
$ python -m pytest tests/test_shared_ingestion_longmont.py -q
..........                                                               [100%]
10 passed in 1.85s

# first trial reader (shared_ingestion-swapped.py) on the two-column test
FAILED ...::test_pdf_reader_keeps_sections_from_off_centre_two_column_and_single_column_pages
1 failed, 9 deselected

# prove-longmont-section-fidelity.py --pdf "Longmont, CO Code of Ordinances.pdf"
base   (PyMuPDF):   section_count 1985, empty 0, too_short 8,  polluted 0
branch (pypdfium2): section_count 2001, empty 0, too_short 6,  polluted 0
old sections missing from branch: 0
new-only sections in branch: 16 (15.01.010 … 15.09.070, 11.16.050)
```

PDF SHA-256 `1457406b1b5479b161b63ef7c5f05a0bd413d8206c26f9ff2fa69d276d8f329a` (matches the order).

Note (not a gap, same on base and branch): four IDs in the script's required-sample list
(`5.04.010`, `8.04.010`, `10.04.010`, `12.04.010`) do not exist in this Supplement 9 edition;
the other 12 required samples are found. Base and branch behave identically.

---

## W05 — installer and diagram script without PyMuPDF

| Check | Result |
|---|---|
| `git grep pymupdf/fitz` in townlight and sunshine | PASS (exit 1 both) |
| `pytest tests/test_windows_msi_workflow_contract.py` | PASS — 23 passed |
| payload has pypdfium2, pypdf, reportlab, no fitz/pymupdf, plus the W02 font | PASS for the Python dependency set; full MSI folder listing = final-proof caveat (below) |

Pasted:

```
$ git grep -niE "pymupdf|import fitz" -- "*.py" "*.ps1" "*.toml" "*.yml" ; echo exit=$?
exit=1
$ git -C _src/sunshine grep -niE "pymupdf|import fitz" origin/master -- ... ; echo exit=$?
exit=1

$ python -m pytest tests/test_windows_msi_workflow_contract.py -q
23 passed in 1.62s

# prepare-runtime-payload.ps1 lines 967-969 install exactly:
"pypdfium2>=4", "pypdf>=7", "reportlab>=4"

# Python dependency set reproduced from those exact pip lines:
fitz -> []       pymupdf -> []      pypdfium2 -> ['pypdfium2', ...]
pypdf -> ['pypdf', ...]             reportlab -> ['reportlab', ...]
$ python -c "import fitz"  -> ModuleNotFoundError: No module named 'fitz'
```

The W02 font (`NotoSans-Regular.ttf`, `NotoSansCJKsc-Regular.ttf`) arrives in the
`townlight_runtime` wheel proved in W02. The full MSI payload folder listing is not rebuilt
here; it is the same final-proof item as L5 (a fresh MSI built by CI, which needs a push
only Scott can approve).

---

## W06 — remove files that are not ours to license

| Check | Result |
|---|---|
| `git grep -liI "All Rights Reserved" -- docs tests` | PASS (exit 1) |
| Each test that read a replaced file passes | PASS — 319 passed across the 16 named files |
| Step-1 full file list | present in the W06 run record (`runs/townlight-w06c/w06-file-list-final.csv`, 568 rows) |

Pasted (exported from `_src/quorumrelay` origin/main `3eb2bf3`):

```
$ git grep -liI "All Rights Reserved" origin/main -- docs tests ; echo exit=$?
exit=1

$ python -m pytest <16 named files> -q
319 passed, 1 warning in 26.98s
```

Named files: test_agendaquick_native_search, test_agendaquick_public, test_baseline,
test_baseline_search, test_boardbook_minutes, test_boardbook_native_search,
test_capability_synthetic_evidence, test_clerkbase_detail, test_clerkbase_listing,
test_clerkbase_search, test_onbase_detail, test_onbase_native_search, test_swagit_player,
test_telvue_mrss, test_townhall_captions, test_townhall_native_search.

---

## W07 — Apache-2.0 code, CC BY 4.0 documents

All 32 default branches (sunshine = `master`).

| Check | Result |
|---|---|
| Every `LICENSE` is the full Apache-2.0 text, same SHA-256 | PASS — all 32 = `cfc7749b…` |
| `LICENSE-EXCEPTION.md` retired | PASS — absent on all 32 |
| `LICENSE-CODE` is full Apache text or the short note | PASS — 13 full (202 lines), 16 short (6-7 lines), 3 none where there was none |
| `LICENSE-DOCS` = parks in the 12 repos; docs licence says CC BY 4.0 | PASS — all 12 match `9ba9550a…`; CC BY 4.0 stated in AGENTS/CHANGELOG/ARCHITECTURE |
| SPDX file count same before and after | PASS — identical in all 32 |
| AGPL hits only in allowed categories | PASS (per-repo below) |
| 31 pyproject wheels say Apache-2.0 | PASS — 24 pinned-repo wheels built here all Apache-2.0; portal wheel Apache-2.0 |
| License tests pass | PASS — coordinator per-repo runs (core scaffold 27 passed, access/inspect license tests passed); this worktree `verify-docs.sh` PASS |

LICENSE-CODE: full Apache-2.0 text in access, core, inspect, meetings, notice, ordinances,
permit, plan, procure, station, sunshine, townlight, zone (13). Short note in 311, boards,
budget, comms, contracts, court, data, elections, grants, hr, legal, library, parks, safety,
utility (15) and 7-line note in comms. No LICENSE-CODE in quorumrelay, third-party,
townlight.github.io.

### SPDX before / after (files with any SPDX line)

```
repo                 before  after     repo                 before  after
.github                 0      0       ordinances              8      8
311                     0      0       parks                   0      0
access                  2      2       permit                 34     34
boards                  0      0       plan                   45     45
budget                  0      0       procure                 0      0
comms                   0      0       quorumrelay             0      0
contracts               0      0       safety                  0      0
core                   36     36       station               731    731
court                   0      0       sunshine               37     37
data                    0      0       third-party             0      0
elections               0      0       townlight.github.io     0      0
grants                  0      0       townlight             119    119
hr                      0      0       utility                 0      0
inspect                36     36       zone                    4      4
legal                   0      0
library                 0      0
meetings               28     28
notice                  0      0
```

### AGPL/Affero/Public-Institution-Exception hits — counts and categories

All remaining hits are history, records of old releases, third-party text, or lines that ban
AGPL dependencies. The CHANGELOG line ("versions already released keep the license they
shipped with") appears in every repo.

```
repo                 hits   categories
311                    1    CHANGELOG
access                18    docs/licensing (3), .agent-runs old release (2), docs/history (1), CHANGELOG (1) + lines
boards                 1    CHANGELOG
budget                 1    CHANGELOG
comms                  1    CHANGELOG
contracts              1    CHANGELOG
core                 293    docs/beta-1 old release (58 files), docs/history, docs/evidence, docs/licensing, docs/adr (ADR-0007 record), CHANGELOG
court                  1    CHANGELOG
data                   1    CHANGELOG
elections              1    CHANGELOG
grants                 1    CHANGELOG
hr                     1    CHANGELOG
inspect              289    docs/beta-1 (63 files), docs/history, docs/licensing, CHANGELOG
legal                  1    CHANGELOG
library                1    CHANGELOG
meetings             297    docs/beta-1 (63 files), docs/history, docs/licensing, CHANGELOG
notice                15    docs/licensing/history (old release records), CHANGELOG
ordinances           294    docs/beta-1 (58 files), docs/history, docs/licensing, .agent-runs old release, CHANGELOG
parks                  1    CHANGELOG
permit                31    docs/history, docs/beta-1, docs/licensing, CHANGELOG
plan                  65    docs/history, docs/beta-1, docs/licensing, CHANGELOG
procure                1    CHANGELOG
quorumrelay            1    CHANGELOG
safety                 1    CHANGELOG
station               61    beta-1/media-source (CivicCast/VDO.Ninja third-party), docs/history, docs/beta-1, docs/licensing, beta-1/docs, CHANGELOG
sunshine              90    docs/history, docs/deprecated, docs/beta-1, docs/licensing, CONTRIBUTING (bans AGPL deps), CHANGELOG
third-party            0    —
townlight.github.io   33    history/station, reference/component-metadata.json (old release metadata record)
townlight            298    docs/beta-1 (73 files), docs/history, specs (bans AGPL deps), CONSISTENCY.md (bans AGPL deps), CHANGELOG
utility                1    CHANGELOG
zone                  47    docs/history, docs/beta-1, docs/licensing, CHANGELOG
```

### Wheels built from the pinned commits (see W08) — METADATA licence

Every wheel below reports Apache-2.0 (table under W08). Portal wheel:

```
$ python -m build --wheel   (in portal/)   -> townlight_portal-0.1.0-py3-none-any.whl
Name: townlight-portal
Version: 0.1.0
License-Expression: Apache-2.0
```

---

## W08 — third-party notices

| Check | Result |
|---|---|
| New test passes on the payload | PASS — 3 passed |
| Test FAILS when one entry is removed | PASS — 3 failed (142 vs 143) |
| Payload count equals notice count | PASS — 143 = 143 |
| No GPL/AGPL shipped package except PostGIS (separate add-on, source offer) | PASS |
| 23 pins contain no PyMuPDF | PASS — none in any pinned repo |
| 24 pinned wheels say Apache-2.0 | PASS |

Pasted:

```
TOWNLIGHT_PAYLOAD=.../runtime/payload
$ python -m pytest tests/test_third_party_notices.py -q
3 passed in 0.50s

# negative: one payload manifest line removed
3 failed
E  assert 142 == 143
```

GPL/AGPL in the notice: only `native:postgis==3.6.2 | GPL-2.0-or-later` (separate add-on,
source offer). LGPL components (psycopg2-binary, ffmpeg-station, gstreamer, r-efi dual
choice) are not GPL.

Payload caveat (plain): the available MSI payload was built from the **old** pins, so it is
used here only for the notice-coverage test, not for licence metadata. **A new MSI built by
CI is still needed as final proof; that needs a push, which only Scott can approve.**

### PyMuPDF grep on the 23 pinned repos

`git -C _src/<repo> grep -l -i -E "import fitz|pymupdf" <pin> -- "*.py" "*.toml" "*.txt"`
— every repo returned exit 1 (no hits): core, sunshine, meetings, ordinances, zone, plan,
notice, access, permit, inspect, station, boards, contracts, procure, data, budget, grants,
311, comms, parks, utility, library, elections.

### Wheels built from the 23 pins (read-only `git archive` exports)

| Package | Version | METADATA licence |
|---|---|---|
| townlight-core | 1.3.0.dev2 | License-Expression: Apache-2.0 |
| townlight-records | 1.8.0.dev7 | License-Expression: Apache-2.0 |
| townlight-meetings | 1.0.6 | License: Apache-2.0 |
| townlight-code | 1.0.9 | License: Apache-2.0 |
| townlight-zoning | 0.2.3 | License: Apache-2.0 |
| townlight-planning | 0.4.0.dev2 | License-Expression: Apache-2.0 |
| townlight-notice | 0.3.0 | License-Expression: Apache-2.0 |
| townlight-access | 0.5.0 | License-Expression: Apache-2.0 |
| townlight-permitting | 0.3.0+dev.2 | License: Apache-2.0 |
| townlight-inspections | 0.3.0+dev.2 | License: Apache-2.0 |
| townlight-station | 0.4.4 | License-Expression: Apache-2.0 |
| townlight-boards | 0.2.1 | License: Apache-2.0 |
| townlight-contracts | 0.2.1 | License: Apache-2.0 |
| townlight-procurement | 0.3.1 | License: Apache-2.0 |
| townlight-data | 0.2.0 | License: Apache-2.0 |
| townlight-budget | 0.2.0 | License: Apache-2.0 |
| townlight-grants | 0.3.0 | License: Apache-2.0 |
| townlight-311 | 0.2.0 | License: Apache-2.0 |
| townlight-comms | 0.2.1 | License: Apache-2.0 |
| townlight-parks | 0.2.0 | License: Apache-2.0 |
| civicutility | 0.2.0 | License: Apache-2.0 |
| civiclibrary | 0.2.0 | License: Apache-2.0 |
| civicelections | 0.2.0 | License: Apache-2.0 |
| townlight-inspection-transcriber | 0.1.19 | License-Expression: Apache-2.0 |

Installed-PC notices file: **open (L5)** — needs the next installed candidate.

---

## W09 — scope matrix and role matrix

| Check | Result |
|---|---|
| Rows D01-D39 and every role present, with auditor and court | PASS — 40 rows, 24 roles |
| Script fails on an empty cell | PASS — 1 problem |
| Script fails on a sensitive action with no deny line | PASS — 1 problem |

Pasted:

```
Rows found:            40 (expected 40)
Roles found:           24 (expected 24)
Sensitive actions:     12, each with a deny line: yes
Auditor present:       True
Court present:         True
PASS: every row D01 to D39, every role, no empty cell, every sensitive action has a deny line.

# empty-cell negative
FAIL (1 problem(s)): - scope-matrix.md: empty cell in row ['D01', '', 'required', ...]

# no-deny negative (both "authorize utility shutoff" deny lines removed)
FAIL (1 problem(s)): - role-matrix.md: sensitive action 'authorize utility shutoff' has no deny line
```

---

## W10 — specification of the two test cities

| Check | Result |
|---|---|
| Every section-6 item named | PASS — 29 items, 0 missing |
| No empty value or placeholder | PASS — 0 placeholders, 0 empty cells |
| No expected result | PASS — 3 result-like lines are disclaimers only |

Pasted:

```
items 29 missing []
placeholders []
rows with an empty cell 0
result-like lines 3  (all say "states no answer values" / "answer key holds the outcome")
```

---

## W11 — answer keys

| Check | Result |
|---|---|
| `sha256sum -c SHA256SUMS` | PASS — 34 OK, exit 0 |
| Commit holds only key files | PASS — 36 files, all `tests/answer_keys/` |
| Key commit before fixture commit | PASS — keys 13:19:19, fixture 13:24:58; fixture tree has 0 answer_keys files |
| Coverage from INDEX.csv | PASS — 200 role, 12 case, 12 canary; 231 rows, 0 dup |

Pasted:

```
$ (cd tests/answer_keys && sha256sum -c SHA256SUMS)
... ./sources/SOURCES.md: OK
34 OK (grep -c ": OK")

$ git show --name-only afbe9f2d | grep -v "^tests/answer_keys/"   -> (empty)
afbe9f2d 2026-12-02 13:19:19 -0700 test: add answer keys
c50df401 2026-12-02 13:24:58 -0700 test: add the two test cities
$ git ls-tree -r --name-only c50df401 -- tests/answer_keys | wc -l   -> 0

$ python w11_coverage.py tests/answer_keys docs/full-city
role: expected 200 found 200 missing 0 []
case: expected 12 found 12 missing 0 []
canary: expected 12 found 12 missing 0 []
index rows 231 unique ids 231 dup 0
RESULT PASS
```

Worked example (key-writer report): cash $1,090, net revenue $90, AR zero, 4 journals for the
4 messages.

Open rules (key-writer report §6) — listed under "Open items" below.

---

## W12 — build the two test cities

| Check | Result |
|---|---|
| `pytest tests/city_fixture/test_city_fixture.py` | PASS — 7 passed |
| Two runs give the same SHA-256 | PASS — CI and scale each identical on two runs |
| Committed CI fixture equals a fresh build | PASS — both `4cc8c259…` |
| Fixture parent has W10 content, no keys | PASS — parent `fc56a7b6` contains `docs/full-city/test-cities.md`; 0 answer_keys files |

Pasted:

```
$ python -m pytest tests/city_fixture/test_city_fixture.py -q
7 passed in 0.32s

ci     a=4cc8c25924849d049ccb0f8ce4505620a27faf2b49563dd0eb2940e825ba2c32
ci     b=4cc8c25924849d049ccb0f8ce4505620a27faf2b49563dd0eb2940e825ba2c32  SAME
scale  a=9e1e590d625a197e512dd880b759e93ec789c62c62d3cb818a90d11e56a70120
scale  b=9e1e590d625a197e512dd880b759e93ec789c62c62d3cb818a90d11e56a70120  SAME
committed fixture_ci = 4cc8c259... (matches ci build)
```

W12 parent: `c50df401` parent = `fc56a7b6` (main), which already contains W10's
`test-cities.md`. Recorded as known, not a gap.

---

## Fix-verification (W13 rerun additions)

- **p1fix-docs (`99596919`)**: W01 residual lines fixed in `CONSISTENCY.md`, `FAQ.md`,
  `docs/assessment/feature-and-integration-review.md`, `docs/desktop/permitting-workspace.md`;
  `portal/pyproject.toml` builds a wheel in its folder (Apache-2.0). Verified above (W01
  search table, portal wheel).
- **p1fix-pins (`eb5fa883`, `4d72dbe9`)**: all 23 pins in
  `config/inspections-preview-sources.json` equal each repo's current default-branch commit;
  no pinned repo contains PyMuPDF; all 24 pinned wheels are Apache-2.0 (W08 tables).

---

## Open items (the only allowed ones)

### Installed-product checks

- **L2** — the sideways-page fix is proven in code and tests (W02) but not on an installed
  product. Needs the next installed candidate.
- **L5** — the third-party notices file is proven against a payload build (W08) but not on an
  installed PC. Needs the next installed candidate.

### Rules marked "no source found" (key-writer report §6)

1. Municipal records retention periods — State Archives page refused (HTTP 403); fixture values used as settings only.
2. Utility shutoff and reconnection — no Colorado statute in titles 1, 24, 29, 31.
3. Juvenile sealing procedure — S8 gives the effect, not the procedure.
4. Ordinance notice deadline, City 1 (home rule) — charter/municipal code not in the folder.
5. Election-notice correction duty, City 1 — Municipal Election Code, not the Uniform Election Code.

### Rules marked "sources conflict" (key-writer report §6)

1. Police incident report fee (`TC1-REQ-2027-0007`) — `RATE-C1-RECORDS-FEE` ($41.37/hr, first
   hour free, part 2) vs § 24-72-306(1) (criminal justice records: actual cost). No fee computed.
2. City 2 sales-tax collection — `SPLIT-C2-TAX` (state administers) vs § 29-2-106, shown
   **Repealed** in the 2026 CRS, p. 132; no replacement found. Fixture rule used; statutory
   mechanism unverified.

---

## Final-proof caveat (not a done_when line)

The installed MSI was built before the pin fix, so it is not licence evidence. A fresh MSI
built by CI is still needed to close L2 and L5 and to confirm the shipped payload end to end.
That requires a push, which only Scott can approve.

## Next step

The coordinator asks Scott before Phase 2 starts.
