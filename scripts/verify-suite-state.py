#!/usr/bin/env python3
"""Verify exact pinned Townlight source and optional candidate/delivered artifacts.

The pinned source set lives in `installer/modules.json` and `config/suite-state.json`;
as of 2026-12-03 all 23 module pins point at their Apache-2.0 default-branch commit.
As of 2026-12-08 the 22 module pins point at their Phase 2 default-branch commit
and the pinned Core package version is 1.3.0.dev3.
As of 2026-12-09 the Townlight Station pin is the storage-fix commit
9ba1aa3d74bb9750ca0c9abf5faba3b91a9e141e (0.4.4, no version change).
As of 2026-12-20 the pinned Core package version is 1.3.0.dev4; Records is
1.8.3, Meetings 1.0.9 and Code 1.0.11, and the other modules are re-pinned with
no version change.
As of 2026-12-22 the Townlight Records pin is the request pile commit
6c3fce32ad1dfef149f8e4d40997eed7ce42d49c (1.8.3, no version change).
As of 2026-12-23 the Townlight Records pin is the repeat finder commit
6cf2aa3d83baf73e05e7167e029971b8d38b9051 (1.8.3, no version change).
As of 2026-12-24 the Townlight Records pin is the local AI step commit
332d4a1676a4c88cbba6d5d3440b441023e08376 (1.8.3, no version change).
As of 2026-12-25 the Townlight Records pin is the draft answers commit
c4d50226048fe9fa690328f87c2c735ad7d5b538 (1.8.3, no version change).
On the same day it moves on to the released copies commit
b421dd1e6c1bd654b64b1d67f17de97cac7d0266 (1.8.3, no version change).
As of 2026-12-26 the Townlight Records pin is the website server commit
e2818f922c17276b06a90232adb90217fb137565 (1.8.3, no version change).
On the same day it moves on to the paged state and search commit
19ad5c4b343bfb3c3f91231ecb831649b59cff3b (1.8.3, no version change).
On the same day it moves on to the mail sign-in commit
242f1d3219346453f0f9aa6dc93a540b832c25e8 (1.8.3, no version change).
On the same day it moves on to the native account race fix commit
e9cddb2daac941348a9e56956a8d0d799fd11bdb (1.8.3, no version change).
As of 2027-01-02 all 24 module pins move to their current commits, and the pinned
Core package version is 1.3.0.dev7. The published Windows 1.13.0.3 stays on
1.3.0.dev4.
"""
from candidate_verifier import main

if __name__ == "__main__":
    raise SystemExit(main())
