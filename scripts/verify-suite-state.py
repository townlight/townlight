#!/usr/bin/env python3
"""Verify exact pinned Townlight source and optional candidate/delivered artifacts.

The pinned source set lives in `installer/modules.json` and `config/suite-state.json`;
as of 2026-12-03 all 23 module pins point at their Apache-2.0 default-branch commit.
As of 2026-12-08 the 22 module pins point at their Phase 2 default-branch commit
and the pinned Core package version is 1.3.0.dev3.
As of 2026-12-09 the Townlight Station pin is the storage-fix commit
9ba1aa3d74bb9750ca0c9abf5faba3b91a9e141e (0.4.4, no version change).
"""
from candidate_verifier import main

if __name__ == "__main__":
    raise SystemExit(main())
