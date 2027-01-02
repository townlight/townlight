# Downstream Pin Lockstep Record

## January 2, 2027 — Core 1.3.0.dev7 and all module source-pin refresh

The Townlight Core package version for the next Windows build moves to
`1.3.0.dev7`. Every `source_commit` pin in `installer/modules.json`,
`config/suite-state.json` and `config/inspections-preview-sources.json` moves to
the commits below. No module package version changes. The parts now bring the
Agent-Ready Standard helpers. The Records pin brings the repairs of the January
2027 fault list. No part adds a database
migration. The published Windows
1.13.0.3 stays on Core `1.3.0.dev4`. No release, signing, tag or publication is
performed.

| Repo | Module | New source pin |
|---|---|---|
| townlight/core | townlight_core | `f55f4f5db382265e22aeda0d3dc0672a2af0e509` |
| townlight/sunshine | townlight_records | `6e12f4978ccbc37fc49d5b5ec1184dfeba34c198` |
| townlight/meetings | townlight_meetings | `c07bbcdfd3ff7aa997a1d564b003f180750e3aff` |
| townlight/ordinances | townlight_code | `08e0dc83750a0c1762bdc4934d50c6716e638bbe` |
| townlight/zone | townlight_zoning | `c58df8aa60124522f7079d51f7a66bae9da18c3f` |
| townlight/plan | townlight_planning | `1e8908bd6033f28cf95ebb76589f1e867b6be186` |
| townlight/notice | townlight_notice | `e2b06af385e53546d57fecf8a86daa7e156ee378` |
| townlight/access | townlight_access | `dcaf9360a73fb84a9dcae7572e8c8c8497a73185` |
| townlight/permit | townlight_permitting | `b0ab46b16c16eb6aa2c703857676ce85864948ad` |
| townlight/inspect | townlight_inspections | `b0b567e5a9dcb8e0e8172d79be65415e869af38c` |
| townlight/station | townlight-station | `8d3a3150ed136db22de50a6dfe3322cc0af32719` |
| townlight/boards | townlight_boards | `07dd83d6de08fbc9d0329ac27cd0e6a396da91b0` |
| townlight/contracts | townlight_contracts | `ec65cb9c9837f7b604d5bda90794565de6cfd324` |
| townlight/procure | townlight_procurement | `0e53198cfd9ea3caf0dffb051513bbdbea405c27` |
| townlight/data | townlight_data | `c739668714081c9f6ac35a66371114199010fdc1` |
| townlight/budget | townlight_budget | `cbf302c4f0668bd43f5b91790b7829d09f5956d6` |
| townlight/grants | townlight_grants | `597728d493bc9fd52fc7fdebfc8d61d58d6d45a7` |
| townlight/311 | townlight_311 | `6a6763afce77a762bebc4032a84ce0117180e610` |
| townlight/comms | townlight_comms | `0c3554cf1eb7802cc9d9f205df8d9feaccab49de` |
| townlight/parks | townlight_parks | `ef9f29731e57e60c2d2e26f03dc40f7d455fd4b0` |
| townlight/utility | townlight_utilities | `9dd318be19ea42819c02dab4a2d520580d4e5c05` |
| townlight/library | townlight_library | `a993f68b0a994127ffa477178676789ed7d915bb` |
| townlight/elections | townlight_elections | `9fc732a9201786cedb43026e00faf45b96219089` |
| townlight/safety | townlight_safety | `63f7263fd632fb0e858a1c85039a1dea4356c926` |

## December 26, 2026 — Records mail sign-in source-pin refresh to the native account race fix

The Townlight Records `source_commit` pin in `installer/modules.json`,
`config/suite-state.json` and `config/inspections-preview-sources.json` moves
from `242f1d3219346453f0f9aa6dc93a540b832c25e8` to
`e9cddb2daac941348a9e56956a8d0d799fd11bdb` (1.8.3, no version change). The new
pin brings in the first-load native account race fix: concurrent first-load
routes on a fresh database no longer fail with a duplicate-key error on the
native user row. No database migration is added. Live sign-in with a real
tenant is still not proved. The Core requirement stays at `1.3.0.dev4`.
No module package version changes. No module release, signing, tag or
publication is performed, and no new release claim is made.

## December 26, 2026 — Records mail sign-in source-pin refresh

The Townlight Records `source_commit` pin in `installer/modules.json`,
`config/suite-state.json` and `config/inspections-preview-sources.json` moves
from `19ad5c4b343bfb3c3f91231ecb831649b59cff3b` to
`242f1d3219346453f0f9aa6dc93a540b832c25e8` (1.8.3, no version change). The new
pin adds the server part of the request-mailbox sign-in with Microsoft 365 or
Google (read-only `Mail.Read` / `Mail.Read.Shared` / `gmail.readonly`) and
database migration `037_mail_sign_in`. Live sign-in with a real tenant is not
yet proved. The Core requirement stays at `1.3.0.dev4`.
No module package version changes. No module release, signing, tag or
publication is performed, and no new release claim is made.

## December 26, 2026 — Safety D20 CJI refusal and role picker source-pin refresh

The Townlight Safety (`civicsafety` 0.1.1, module `townlight_safety`, repository
`townlight/safety`) `source_commit` pin in `installer/modules.json`,
`config/suite-state.json` and `config/inspections-preview-sources.json` moves
from `33699dd111226cea12127f6653a3516312da0e14` to
`ddd525604f1a345eeb11911f142894b25efb62fd`. The new pin refuses CJI-like text in
D20 training records and aggregate statistics before storage or audit. The
Core requirement stays at `1.3.0.dev4`. Installed acceptance is still pending;
the module is not in Windows 1.13.0.2. No module package version changes, and
no module release, signing, tag or publication is performed.

## December 26, 2026 — Records paged state and search source-pin refresh

The Townlight Records `source_commit` pin in `installer/modules.json` and
`config/suite-state.json` moves from
`e2818f922c17276b06a90232adb90217fb137565` to
`19ad5c4b343bfb3c3f91231ecb831649b59cff3b` (1.8.3, no version change). The new
pin adds the bounded list and search routes for Records requests,
notifications, publications, and audit entries. It adds no database migration.
The Core requirement stays at `1.3.0.dev4`.
No module package version changes. No module release, signing, tag or
publication is performed, and no new release claim is made.

## December 26, 2026 — Records website server source-pin refresh

The Townlight Records `source_commit` pin in `installer/modules.json` and
`config/suite-state.json` moves from
`b421dd1e6c1bd654b64b1d67f17de97cac7d0266` to
`e2818f922c17276b06a90232adb90217fb137565` (1.8.3, no version change). The new
pin adds the server for public records requests from the town website, with
database migration `036_records_website`, the fix that keeps a held-back
original out of release packages, and the `piles_wait` compatibility field. The
Core requirement stays at `1.3.0.dev4`.
No module package version changes. No module release, signing, tag or
publication is performed, and no new release claim is made.

## December 25, 2026 — Records released copies source-pin refresh

The Townlight Records `source_commit` pin in `installer/modules.json` and
`config/suite-state.json` moves from
`c4d50226048fe9fa690328f87c2c735ad7d5b538` to
`b421dd1e6c1bd654b64b1d67f17de97cac7d0266` (1.8.3, no version change). The new
pin adds the service for the reuse of released copies that the new boxes in the
request pile need, and keeps old local AI work from writing over a new start. It
adds database migration `035_release_reuse`. The Core requirement stays at
`1.3.0.dev4`.
No module package version changes. No module release, signing, tag or
publication is performed, and no new release claim is made.

## December 25, 2026 — Records draft answers source-pin refresh

The Townlight Records `source_commit` pin in `installer/modules.json` and
`config/suite-state.json` moves from
`332d4a1676a4c88cbba6d5d3440b441023e08376` to
`c4d50226048fe9fa690328f87c2c735ad7d5b538` (1.8.3, no version change). The new
pin adds the draft answers service that the new Answer box needs, stops sending
other requests to the walk-up screen, and corrects the AI policy templates. It
adds database migration `034_draft_answers`. The Core requirement stays at
`1.3.0.dev4`.
No module package version changes. No module release, signing, tag or
publication is performed, and no new release claim is made.

## December 25, 2026 — Safety D20 candidate pin

Townlight Safety (`civicsafety` 0.1.1, module `townlight_safety`, repository `townlight/safety`) is added to `installer/modules.json` and `config/suite-state.json` at source pin `33699dd111226cea12127f6653a3516312da0e14`, and to `config/inspections-preview-sources.json` for the unpublished `inspections-preview` candidate on Core `1.3.0.dev4`. Installed acceptance is pending; the module is not in Windows 1.13.0.2. No module release, signing, tag or publication is performed, and no new release claim is made.

## December 24, 2026 — Records local AI step source-pin refresh

The Townlight Records `source_commit` pin in `installer/modules.json` and
`config/suite-state.json` moves from
`6cf2aa3d83baf73e05e7167e029971b8d38b9051` to
`332d4a1676a4c88cbba6d5d3440b441023e08376` (1.8.3, no version change). The new
pin adds an optional local AI step to the request pile, off by default, and corrects three reading faults.
No module package version changes. No module release, signing, tag or
publication is performed, and no new release claim is made.

## December 23, 2026 — Records repeat finder source-pin refresh

The Townlight Records `source_commit` pin in `installer/modules.json` and
`config/suite-state.json` moves from
`6c3fce32ad1dfef149f8e4d40997eed7ce42d49c` to
`6cf2aa3d83baf73e05e7167e029971b8d38b9051` (1.8.3, no version change). The new
pin makes the request pile find more repeats and keep different requests apart.
No module package version changes. No module release, signing, tag or
publication is performed, and no new release claim is made.

## December 22, 2026 — Records request pile source-pin refresh

The Townlight Records `source_commit` pin in `installer/modules.json` and
`config/suite-state.json` moves from
`0f3a1fda610b3ffd648d543138b0995d7ffd0e55` to
`6c3fce32ad1dfef149f8e4d40997eed7ce42d49c` (1.8.3, no version change). The new
pin adds the request pile service that the new Request pile tab needs.
No module package version changes. No module release, signing, tag or
publication is performed, and no new release claim is made.

## December 20, 2026 — Core 1.3.0.dev4 and module source-pin refresh

The pinned Townlight Core package version moves to `1.3.0.dev4`, Townlight
Records moves to `1.8.3`, Townlight Meetings to `1.0.9`, and Townlight Code to
`1.0.11`. Every module `source_commit` pin in `installer/modules.json` and
`config/suite-state.json` moves to the commits below; the other modules are
re-pinned with no package version change, and Townlight Station stays at
`9ba1aa3d74bb9750ca0c9abf5faba3b91a9e141e` (0.4.4). No module release, signing,
tag or publication is performed, and no new release claim is made.

| Repo | Module | New source pin |
|---|---|---|
| townlight/core | townlight_core | `c1e2bbc9d27ca725f900e447ac6ac61ac5776135` |
| townlight/sunshine | townlight_records | `0f3a1fda610b3ffd648d543138b0995d7ffd0e55` |
| townlight/meetings | townlight_meetings | `a6571b42ea5c5a406ef3676b2aec68fafce80cb7` |
| townlight/ordinances | townlight_code | `ad60be29575c38adc320760e825ae665360681d7` |
| townlight/zone | townlight_zoning | `4aa06a2dba4692a31d13119c08aea923e1d8ef85` |
| townlight/plan | townlight_planning | `4ee15fc61b34c58460d272d34a33352f1fd1b8cd` |
| townlight/notice | townlight_notice | `c6e9231c0d085f3efbd821decb7b2db312d3140c` |
| townlight/access | townlight_access | `006349e2139868fa4ab878d0fb17b4cd3575afa2` |
| townlight/permit | townlight_permitting | `7abd573f8909563c1d0c5174c69984364a734352` |
| townlight/inspect | townlight_inspections | `95c2245115648fe69dbbfc4de226e62a8cfc44ef` |
| townlight/boards | townlight_boards | `73ab72a3cc10232d7a97d111f9545d3afc640709` |
| townlight/contracts | townlight_contracts | `4520eadf5b0bc75b78ad5ac71c4a0f453a90a515` |
| townlight/procure | townlight_procurement | `98a75f6a2ed8512e216d5cbba339335a0e3d4c54` |
| townlight/data | townlight_data | `a587f01acdd865828f9b3993b2aa6e9540348b7a` |
| townlight/budget | townlight_budget | `b75364d3ac222be37888beafd0c0d177d3bca2fd` |
| townlight/grants | townlight_grants | `d8df286c36d4abddf3ad4c21595eb32016e29844` |
| townlight/311 | townlight_311 | `072af2a1722d82bcb21e40a92502632c8ea341c1` |
| townlight/comms | townlight_comms | `3ad0b7dbb3675b2fd83d5aeff6e3fab9da66d6b8` |
| townlight/parks | townlight_parks | `2dd53169965901f6e33c09e705ac31e7e2b99cc4` |
| townlight/utility | townlight_utilities | `ba200b47eea594e248a9851089c3903f35652c03` |
| townlight/library | townlight_library | `fb87eacfdb008637efa44fc338cda43b60d8dd8f` |
| townlight/elections | townlight_elections | `0132311d95b38e0fb89fa38860d9da881956f88a` |

## December 9, 2026 — Station recorder storage source-pin refresh

The Townlight Station `source_commit` pin in `installer/modules.json` and
`config/suite-state.json` moves from
`15a8c3b35f2c6b1afe58e5cff86cfc2d116772c3` to
`9ba1aa3d74bb9750ca0c9abf5faba3b91a9e141e` (0.4.4, no version change). The new
pin adopts the recorder storage fix made before the Apache-2.0 relicense, which
lets an upgraded Station accept its own storage. No module package version
changes. No module release, signing, tag or publication is performed, and no
new release claim is made.

## December 8, 2026 — Phase 2 installer source-pin refresh

All 22 module `source_commit` pins in `installer/modules.json` and
`config/suite-state.json` move from the Phase 1 commits to each repo's Phase 2
default-branch commit. The pinned Core package version moves from
`1.3.0.dev2` to `1.3.0.dev3`. Townlight Station stays at
`15a8c3b35f2c6b1afe58e5cff86cfc2d116772c3` (0.4.4). No module package version
changes. No module release, signing, tag or publication is performed, and no
new release claim is made.

| Repo | Module | Old source pin | New source pin |
|---|---|---|---|
| townlight/core | townlight_core | `6fff0c2283f766556ecccce4d4581dece5517d7c` | `1df4f23a6b5a548049374fe2a11f7573cb9c663a` |
| townlight/sunshine | townlight_records | `d038725774a086b9b74ce25bf8c76cb58c3b00d6` | `d264c6cf456f3b289d6728b736b3e9c92217ca54` |
| townlight/meetings | townlight_meetings | `1995b2c22d8afa7c96966be1cdcc26901163d967` | `8a0dae54c42381f0f4ce76a9ba8e4caf1b170b8e` |
| townlight/ordinances | townlight_code | `241a051e2bd8eec72745b75e678b2fc3e9a14aca` | `a08d6f13ed636d1f5d652bfff496be73e4ceb947` |
| townlight/zone | townlight_zoning | `4d258e8b00adcfbc9a496fadfb86b3192c0828c7` | `7796f8c69e8d0011f3832ef0471364971f9a1aa8` |
| townlight/plan | townlight_planning | `e43e1d304ccacc0c48b7198f8c9be47d5f6125c3` | `3a9e09d1ae88241b71443302ea012cf9ad473599` |
| townlight/notice | townlight_notice | `07b947ed2fe26644e4786979a43e09deb382f441` | `067e1568ec5c73f929305c3c1c4da0877c325c96` |
| townlight/access | townlight_access | `04b054e0cd3ee67024b9693345faad3ee6fc9050` | `ce6d47493ecb0cbe15252e4acc7e642619360a1a` |
| townlight/permit | townlight_permitting | `fbdc4de7b7ee52ca15f6a71ef7b671854ff34838` | `c1557a19bdf8e40ec7656996fda89a92eed92b19` |
| townlight/inspect | townlight_inspections | `dc5037d84468ec8b1a4df9bd81a958b67701bf36` | `87ac99f5df32fdaaf6fc8a14ee5ff18f15abfe4a` |
| townlight/boards | townlight_boards | `4095ad962b3dd7b442aa9abb37651bfc6d5c689f` | `aea9e3ca096795bcbce85cf2dce5518664d38f85` |
| townlight/contracts | townlight_contracts | `8fdd02ab27f40e6590e842d3caee7022589eb44f` | `cd4d9b6156f57ff2f3d482b4e7afa2c6efbf7a47` |
| townlight/procure | townlight_procurement | `1abbc39e245f14c98eabd015b98514565165d394` | `8866272101b7c160460afa09d840851f10644620` |
| townlight/data | townlight_data | `c12802c38b330a6dff33dc2e99e39cb9d263ddf5` | `5d5595c61c5cb5a9db9b22d9b4d7b111b9f38275` |
| townlight/budget | townlight_budget | `0099cda756f79f01433ccbefdd224257eee01369` | `7a94c34183c210d7694e017d7a97a20f7dd2e9b3` |
| townlight/grants | townlight_grants | `177110e329ff60ed00bce0a9ea2f133e53ce4de5` | `d7164330a4a56ffd98f608b8897f5caa58a1a8c2` |
| townlight/311 | townlight_311 | `52634f162ca65478af752ab160ac6a598d7f0d49` | `2829468c42af2badf81041a627bcbf29f3f6a5b8` |
| townlight/comms | townlight_comms | `66281b84072f9c5aa34677946a611fea1df91d9c` | `17783c5cb2fecc6eacde86ce907b02faaef0f7f3` |
| townlight/parks | townlight_parks | `fa1f87a48c8d5cff46d4ad7a3a75018558849d87` | `9371661a32d41741dc6008365d39a87830e25304` |
| townlight/utility | townlight_utilities | `fd53beb833c3600edd0878738c7a58f09cb2d15a` | `5f743b5cf43c056e8f87984c4d5c2542775596b3` |
| townlight/library | townlight_library | `7a64c3abdd9786da135e39038a13e41037a27eeb` | `f66765527ffb97d713032b9dcffc935ea6f934d4` |
| townlight/elections | townlight_elections | `4a3a1ff284c4469b881b2eef47472d8c55d5b8a2` | `2ab0abc4bfa9536cd14be5346494166767b20710` |

## December 3, 2026 — Apache-2.0 installer source-pin refresh

All 23 module `source_commit` pins in `installer/modules.json` and
`config/suite-state.json` move from the pre-Phase-1 commits, whose package
metadata still declared AGPL-3.0-only, to each repo's current Apache-2.0
default-branch commit. Package versions otherwise match the new commits;
Townlight Station moves from 0.4.0 to 0.4.4. No module release, signing, tag or
publication is performed, and no new release claim is made.

| Repo | Module | Old source pin | New source pin |
|---|---|---|---|
| townlight/core | townlight_core | `2f6ba9be4a95e3772dc47a3682ac780c5283b626` | `6fff0c2283f766556ecccce4d4581dece5517d7c` |
| townlight/sunshine | townlight_records | `6f375cf0b81a88b4bb89e00a5076b665cad889d9` | `d038725774a086b9b74ce25bf8c76cb58c3b00d6` |
| townlight/meetings | townlight_meetings | `93fea47d9528e283c5835a1ef568f3f0cfa1fd56` | `1995b2c22d8afa7c96966be1cdcc26901163d967` |
| townlight/ordinances | townlight_code | `296c13ac9075ed2849098952dcb1fddfbf4e8cd4` | `241a051e2bd8eec72745b75e678b2fc3e9a14aca` |
| townlight/zone | townlight_zoning | `25e6034304d5ffe30e0f6aad58ad9f73dc78d5f4` | `4d258e8b00adcfbc9a496fadfb86b3192c0828c7` |
| townlight/plan | townlight_planning | `9782f6941d55ed4156f412c04200b79c2070b416` | `e43e1d304ccacc0c48b7198f8c9be47d5f6125c3` |
| townlight/notice | townlight_notice | `b93bd4c907b5cf59e12afc5332ed177ac3e12bfd` | `07b947ed2fe26644e4786979a43e09deb382f441` |
| townlight/access | townlight_access | `6c4f2aefb587eba57f5daa3cff4779530e57a61d` | `04b054e0cd3ee67024b9693345faad3ee6fc9050` |
| townlight/permit | townlight_permitting | `5a3e63694f2eeaa695f4da85ffc0d8308c5827b6` | `fbdc4de7b7ee52ca15f6a71ef7b671854ff34838` |
| townlight/inspect | townlight_inspections | `cd36cae97cba32ac7681d5e9abef378c17241a77` | `dc5037d84468ec8b1a4df9bd81a958b67701bf36` |
| townlight/station | townlight-station | `49274095fe0d9c7c61f66d4b354a3cc2edda2e24` | `15a8c3b35f2c6b1afe58e5cff86cfc2d116772c3` |
| townlight/boards | townlight_boards | `06df86606fe8249c49b1450ff13a40a5ab0aa1e5` | `4095ad962b3dd7b442aa9abb37651bfc6d5c689f` |
| townlight/contracts | townlight_contracts | `216625f1020a7c25bfaec97d5f51ac4381b1fd75` | `8fdd02ab27f40e6590e842d3caee7022589eb44f` |
| townlight/procure | townlight_procurement | `a787a6eff3c0940681eadb70778ea3ac05df64d4` | `1abbc39e245f14c98eabd015b98514565165d394` |
| townlight/data | townlight_data | `a959f5ea2f9fed3b42eaab312a68b4de65f0dfb0` | `c12802c38b330a6dff33dc2e99e39cb9d263ddf5` |
| townlight/budget | townlight_budget | `180fa171f1ec511936fd5c7368d2c15988522b13` | `0099cda756f79f01433ccbefdd224257eee01369` |
| townlight/grants | townlight_grants | `790892f620767a2fcaf6b8f072ff45df15a963c1` | `177110e329ff60ed00bce0a9ea2f133e53ce4de5` |
| townlight/311 | townlight_311 | `e97872e3bbba5bb512d3231f689dbc66f1104134` | `52634f162ca65478af752ab160ac6a598d7f0d49` |
| townlight/comms | townlight_comms | `dc9ed4cc2fe42d7ae1fcc01c81267d7e6c8f63f0` | `66281b84072f9c5aa34677946a611fea1df91d9c` |
| townlight/parks | townlight_parks | `f9617ce680a0c22cf15dce2022480ec7a0a11bf9` | `fa1f87a48c8d5cff46d4ad7a3a75018558849d87` |
| townlight/utility | townlight_utilities | `5ee09fba3154c7d6a5e8b01f4a2ea73004afd682` | `fd53beb833c3600edd0878738c7a58f09cb2d15a` |
| townlight/library | townlight_library | `a718ade5e034e9218ec4f5b146e7a467735abe3b` | `7a64c3abdd9786da135e39038a13e41037a27eeb` |
| townlight/elections | townlight_elections | `54168e2158eb4e0f9356ed980916e2a5d43327d8` | `4a3a1ff284c4469b881b2eef47472d8c55d5b8a2` |

## October 22, 2026 — staff Planning beta preparation only

Planning source `0bf0a7c998cafb9057da81c23861681a9689bf84` assigns package 0.3.0.
Records source `176ea1a09ba59c799f9298f56df44064ec7978ff` assigns package 1.7.4
and synchronizes its OpenAPI version metadata. The beta source manifest is
separate from the preserved P6 development pins and public 1.4 installer registry.
Core stays 1.2.1. Six other module pins are unchanged. No module release, signing,
tag or publication is performed. See the staff beta preparation contract.


Status date: 2026-06-13

This file records the downstream module version/pin changes that accompany the
umbrella release-truth updates. It exists because the Townlight org uses
separate repositories, so a single GitHub PR cannot literally touch every
module `pyproject.toml` and the umbrella docs at the same filesystem path.

For this recovery batch:

| Repo | Branch | Package version | Townlight Core pin |
|---|---|---:|---|
| CivicSuite/civiccode | `release/demote-false-v1` | 0.5.0 | `civiccore-1.0.0-py3-none-any.whl#sha256=92d3d9984e3b3651586a342503f0789464b7618a2a030fce91d736e199d696e0` |
| CivicSuite/civiczone | `release/demote-false-v1` | 0.2.0 | same hash-locked Townlight Core wheel |
| CivicSuite/civicplan | `release/demote-false-v1` | 0.2.0 | same hash-locked Townlight Core wheel |
| CivicSuite/civicpermit | `release/demote-false-v1` | 0.2.0 | same hash-locked Townlight Core wheel |
| CivicSuite/civicinspect | `release/demote-false-v1` | 0.2.0 | same hash-locked Townlight Core wheel |
| CivicSuite/civicgrants | `release/demote-false-v1` | 0.2.0 | same hash-locked Townlight Core wheel |
| CivicSuite/civicprocure | `release/demote-false-v1` | 0.2.0 | same hash-locked Townlight Core wheel |

For the 2026-05-23 city-core release train:

| Repo | PR / release context | Package version | Townlight Core pin |
|---|---:|---:|---|
| CivicSuite/civiccore | v1.2.0 release | 1.2.0 | n/a |
| CivicSuite/civicrecords-ai | v1.7.3 release | 1.7.3 | `civiccore-1.2.0-py3-none-any.whl#sha256=a94ce958e36fb03c8d961e4db4672ce5bcfa25765c57d75886e999cf15703ec7` |
| CivicSuite/civicclerk | v1.0.3 release | 1.0.3 | `civiccore-1.2.0-py3-none-any.whl#sha256=a94ce958e36fb03c8d961e4db4672ce5bcfa25765c57d75886e999cf15703ec7` |
| CivicSuite/civiccode | #70 | 1.0.8 | `civiccore-1.2.0-py3-none-any.whl#sha256=a94ce958e36fb03c8d961e4db4672ce5bcfa25765c57d75886e999cf15703ec7` |

City-core excludes Townlight Access until its depth probe gaps close and a fresh
re-probe passes. Townlight Zoning, Townlight Planning, Townlight Permitting, and Townlight Inspections are not
city-core cars; their v0.2.2 releases are no-functional-upgrade truth-repair
labels that keep the existing Townlight Core v1.1.0 pin.

For the 2026-05-26 city-core non-technical installability PR:

| Repo | PR / branch context | Package version | Townlight Core pin |
|---|---:|---:|---|
| CivicSuite/civiccore | PR #63 / `city-core-non-technical-install-city-core` | 1.2.0 | n/a |
| CivicSuite/civicrecords-ai | PR #100 / `city-core-non-technical-install-city-core` | 1.7.3 | `civiccore-1.2.0-py3-none-any.whl#sha256=a94ce958e36fb03c8d961e4db4672ce5bcfa25765c57d75886e999cf15703ec7` |
| CivicSuite/civicclerk | PR #170 / `city-core-non-technical-install-city-core` | 1.0.3 | `civiccore-1.2.0-py3-none-any.whl#sha256=a94ce958e36fb03c8d961e4db4672ce5bcfa25765c57d75886e999cf15703ec7` |
| CivicSuite/civiccode | PR #74 / `city-core-non-technical-install-city-core` | 1.0.8 | `civiccore-1.2.0-py3-none-any.whl#sha256=a94ce958e36fb03c8d961e4db4672ce5bcfa25765c57d75886e999cf15703ec7` |

No downstream package version or Townlight Core pin moves in this PR set. The change
records installer/productization evidence for the already named city-core cars:
vendored-source Windows/Linux one-click artifacts, Guided/Manual Docker
prerequisite setup paths, first-run wizard smoke evidence, first-run browser QA, 60 GB cleanroom
hygiene, and matching-host lifecycle evidence under
`C:\dev\Claude\CivicSuite-city-core-caboose-item1\.agent-runs\2026-05-26-city-core-non-technical-installable\`.

For the 2026-05-27 P1.2 source-pin bump:

| Repo | Default branch context | Package version | Townlight Core pin | Installer source_commit |
|---|---|---:|---|---|
| CivicSuite/civiccore | main | 1.2.0 | n/a | `f39f1afc76b7bc37f63b76e37a9def8bcb9be0fd` |
| CivicSuite/civicrecords-ai | master, post-PR-#100 merge | 1.7.3 | `civiccore-1.2.0-py3-none-any.whl#sha256=a94ce958e36fb03c8d961e4db4672ce5bcfa25765c57d75886e999cf15703ec7` | `59cabcbe5072d0c843fd57356a7d113bf90537f1` |
| CivicSuite/civicclerk | main | 1.0.3 | `civiccore-1.2.0-py3-none-any.whl#sha256=a94ce958e36fb03c8d961e4db4672ce5bcfa25765c57d75886e999cf15703ec7` | `3bf5293dd6a074140690598a244fce324a988143` |
| CivicSuite/civiccode | main | 1.0.8 | `civiccore-1.2.0-py3-none-any.whl#sha256=a94ce958e36fb03c8d961e4db4672ce5bcfa25765c57d75886e999cf15703ec7` | `d2eaf1392c01cb7cc80e6bac3e2fbf8cb0b398e1` |
PR #183 has green verify, release-lockstep-gate, and installer-cleanroom
checks; exact volatile PR run IDs are recorded in the PR body and run
evidence. Townlight Records PR #100 is green at `d7f84a3` for CI run
`26487863170`. The operator trust path is live regenerated installer evidence:
generated `SHA256SUMS` or release-manifest hashes, `source_commit` checks for
vendored source, and module release hashes/attestations where applicable. The
suite launcher is a local browser front door with local runtime session state,
not a municipal SSO or managed cloud-session claim. The Linux Guided Setup path
uses Docker's signed package repositories where supported. The status is
beta-ready truth-reconciled after audit-full; this is not public-use readiness,
city-ready status, procurement readiness, production readiness, macOS lifecycle
certification, or full-suite promotion.

For the 2026-05-29 city-core post-merge source-pin bump:

| Repo | Default branch context | Package version | Townlight Core pin | Installer source_commit |
|---|---|---:|---|---|
| CivicSuite/civiccore | `main`, post-PR-#64 merge | 1.2.0 | n/a | `9f7e3a5a0156fca779b48076d49c13181d15151c` |
| CivicSuite/civicrecords-ai | `master`, post-PR-#101 merge | 1.7.3 | `civiccore-1.2.0-py3-none-any.whl#sha256=a94ce958e36fb03c8d961e4db4672ce5bcfa25765c57d75886e999cf15703ec7` | `ae34a499c1e0794d3322146369f798f19bd0a146` |
| CivicSuite/civicclerk | `main`, post-PR-#171 merge | 1.0.3 | `civiccore-1.2.0-py3-none-any.whl#sha256=a94ce958e36fb03c8d961e4db4672ce5bcfa25765c57d75886e999cf15703ec7` | `f39d0eeccc6804b86c542b4cdffe4fab0665d503` |
| CivicSuite/civiccode | `main`, post-PR-#76 merge | 1.0.8 | `civiccore-1.2.0-py3-none-any.whl#sha256=a94ce958e36fb03c8d961e4db4672ce5bcfa25765c57d75886e999cf15703ec7` | `a960bba0a2249d118b593dd61bee3a65a69a9d77` |

For the 2026-06-13 city-core source-pin refresh and Townlight Meetings v1.0.4 release:

| Repo | Release / default branch context | Package version | Townlight Core pin | Installer source_commit |
|---|---|---:|---|---|
| CivicSuite/civicrecords-ai | `master`, post-PR-#102 soft AI dependency fix | 1.7.3 | `civiccore-1.2.0-py3-none-any.whl#sha256=a94ce958e36fb03c8d961e4db4672ce5bcfa25765c57d75886e999cf15703ec7` | `538766523ad90ee7553b0ffa75b626d3d4850b17` |
| CivicSuite/civicclerk | v1.0.4 release tag `9f63ab79a0a75611ec3221d77e8577a95501e4c7`; `main`, post-PR-#176 workflow repair | 1.0.4 | `civiccore-1.2.0-py3-none-any.whl#sha256=a94ce958e36fb03c8d961e4db4672ce5bcfa25765c57d75886e999cf15703ec7` | `dae807ec9d1370dd22cf6aba88e4c6fc6b4168d5` |

Townlight Meetings v1.0.4 supersedes v1.0.3 as the city-core clerk package/source
truth. The v1.0.4 release object peels to `9f63ab79a0a75611ec3221d77e8577a95501e4c7`.
Release workflow run `27451630904` passed preflight and verify-build, including
attestation verification, but the draft-release upload step had a directory glob
bug. PR #176 repaired that workflow for future tags; the already-passed v1.0.4
artifact set was then completed from the workflow artifact after checksum
verification. The installer `source_commit` intentionally tracks the current
Townlight Meetings `main` head `dae807ec9d1370dd22cf6aba88e4c6fc6b4168d5`, which is the
same v1.0.4 source line plus the workflow-only release repair. The Townlight Records
AI source pin also advances to post-PR-#102 `master` head
`538766523ad90ee7553b0ffa75b626d3d4850b17` so the remote-only suite verifier and
vendored-source installer stay aligned with the default branch; this does not
change the published Townlight Records v1.7.3 release object. This does not change
Townlight Core or Townlight Code pins, and it does not promote the suite beyond the
existing beta-ready truth-reconciled city-core boundary.

For the Townlight Core v1.0.1 security-hardening recovery patch:

| Repo | PR | Package version | Townlight Core pin |
|---|---:|---:|---|
| CivicSuite/civicinspect | #8 | 0.2.0 | `civiccore-1.0.1-py3-none-any.whl#sha256=561d7a8f73260d50de79351d330876d2cb3488c0e046a2888e82fe09d1e03969` |
| CivicSuite/civiczone | #17 | 0.2.0 | same hash-locked Townlight Core wheel |
| CivicSuite/civicgrants | #7 | 0.2.0 | same hash-locked Townlight Core wheel |
| CivicSuite/civicprocure | #7 | 0.2.0 | same hash-locked Townlight Core wheel |
| CivicSuite/civiccode | #54 | 0.5.0 | same hash-locked Townlight Core wheel |
| CivicSuite/civicplan | #9 | 0.2.0 | same hash-locked Townlight Core wheel |
| CivicSuite/civicpermit | #10 | 0.2.0 | same hash-locked Townlight Core wheel |
| CivicSuite/civicclerk | #155 | 1.0.0 | same hash-locked Townlight Core wheel |

For the Townlight Meetings v1.0.1 QA-001 security-default recovery patch:

| Repo | PR | Package version | Townlight Core pin |
|---|---:|---:|---|
| CivicSuite/civicclerk | #156 | 1.0.1 | `civiccore-1.0.1-py3-none-any.whl#sha256=561d7a8f73260d50de79351d330876d2cb3488c0e046a2888e82fe09d1e03969` |

For the Townlight Records v1.5.0 Townlight Core migration:

| Repo | PR | Package version | Townlight Core pin |
|---|---:|---:|---|
| CivicSuite/civicrecords-ai | #69 | 1.5.0 | `civiccore-1.0.1-py3-none-any.whl#sha256=561d7a8f73260d50de79351d330876d2cb3488c0e046a2888e82fe09d1e03969` |

For the Townlight Core v1.1.0 staff-key gate release:

| Repo | PR | Package version | Townlight Core pin |
|---|---:|---:|---|
| CivicSuite/civiccode | #55 | 0.5.0 | `civiccore-1.1.0-py3-none-any.whl#sha256=3ab146f4fea2ae99640d5b1b013be1a9676de5f91b783eaeaa913043a2ae2b87` |
| CivicSuite/civicplan | #10 | 0.2.0 | same hash-locked Townlight Core wheel |
| CivicSuite/civicpermit | #11 | 0.2.0 | same hash-locked Townlight Core wheel |
| CivicSuite/civicinspect | #9 | 0.2.0 | same hash-locked Townlight Core wheel |
| CivicSuite/civicgrants | #8 | 0.2.0 | same hash-locked Townlight Core wheel |
| CivicSuite/civicprocure | #8 | 0.2.0 | same hash-locked Townlight Core wheel |

Townlight Records and Townlight Meetings remain on the Townlight Core v1.0.1 recovery pin because they were outside the D2/B3 staff-key rollout scope. Townlight Zoning moved to Townlight Core v1.1.0 in its active v1.0.0 release.

For the Townlight Zoning v1.0.0 public-use module release:

| Repo | PR | Version | Townlight Core pin |
|---|---:|---:|---|
| CivicSuite/civiczone | #18 | 1.0.0 | `civiccore-1.1.0-py3-none-any.whl#sha256=3ab146f4fea2ae99640d5b1b013be1a9676de5f91b783eaeaa913043a2ae2b87` |

Townlight Zoning release `v1.0.0` peels to `46a9b4174a91b9337e0d8d355f999d62ac90c2a1`; release workflow `26225509133` published wheel, sdist, and SHA256SUMS assets. This lockstep record promotes only Townlight Zoning and does not promote Townlight Planning, Townlight Permitting, Townlight Inspections, Townlight Grants, Townlight Procurement, queued modules, the full suite, live cross-module records exchange, or macOS lifecycle certification.

For the Townlight Planning v1.0.0 public-use module release:

| Repo | PR | Version | Townlight Core pin |
|---|---:|---:|---|
| CivicSuite/civicplan | #11 | 1.0.0 | `civiccore-1.1.0-py3-none-any.whl#sha256=3ab146f4fea2ae99640d5b1b013be1a9676de5f91b783eaeaa913043a2ae2b87` |

Townlight Planning release `v1.0.0` peels to `5e23679f1122cfb0744e8c71aecdf6cf52283bf0`; main verify run `26229109178`, release workflow `26229189252`, and tag verify run `26229189480` passed. Release assets are wheel `sha256:07bb81db2a33840da26442becbc502e849704d8c5c0c450bd94521272e8f89d7`, sdist `sha256:964e61470d45067627bce9284cbc0e6dc5efbabd66860bb6db9c77ffd0467e50`, and SHA256SUMS `sha256:11642940f4acd54ae29483717c4dd4e640521195bbfc05d6608038fba7dd5a78`. This lockstep record promotes only Townlight Planning and does not promote Townlight Permitting, Townlight Inspections, Townlight Grants, Townlight Procurement, queued modules, the full suite, live cross-module records exchange, or macOS lifecycle certification.

For the Townlight Permitting v1.0.0 public-use module release:

| Repo | PR | Version | Townlight Core pin |
|---|---:|---:|---|
| CivicSuite/civicpermit | #12 | 1.0.0 | `civiccore-1.1.0-py3-none-any.whl#sha256=3ab146f4fea2ae99640d5b1b013be1a9676de5f91b783eaeaa913043a2ae2b87` |

Townlight Permitting release `v1.0.0` peels to `da4ee8e3194eedc15361cf1baf9bab1e5bce5d6f`; main verify run `26233364327`, release workflow `26233455321`, and tag verify run `26233454863` passed. Release assets are wheel `sha256:8b8e7f206b334cd513458e6829b287b3a01e81bf5ba92fefb51035caff8c6cd7`, sdist `sha256:db41d1080aeda5c1aebe6467bd27817962ffe990180086f11af53cfcd8ee7c02`, and SHA256SUMS `sha256:49dfde33f2b92e27b6db236738dfbb093722743841ee065cd88b2a43f5cf8c08`. This lockstep record promotes only Townlight Permitting and does not promote Townlight Inspections, Townlight Grants, Townlight Procurement, queued modules, the full suite, live cross-module records exchange, or macOS lifecycle certification.

For the Townlight Inspections v1.0.0 public-use module release:

| Repo | PR | Version | Townlight Core pin |
|---|---:|---:|---|
| CivicSuite/civicinspect | #10 | 1.0.0 | `civiccore-1.1.0-py3-none-any.whl#sha256=3ab146f4fea2ae99640d5b1b013be1a9676de5f91b783eaeaa913043a2ae2b87` |

Townlight Inspections release `v1.0.0` peels to `a018241d801feb89e9ff5bf29666edbeda6a2c9a`; main verify run `26236492518`, release workflow `26236555671`, and tag verify run `26236555694` passed. Release assets are wheel `sha256:b03c5345eee8c2266af8e2135c959ab33e06b7e881bcad10ed63b5d2b18c0ffe`, sdist `sha256:910fe253cd878fa7211e6a374972e69f24355c20ba1018627e98ecb0d6ce9811`, and SHA256SUMS `sha256:cf97455ff0bbdfe2834a8771c6089bb57e93c1bfe9b59159b1b9b44e88263d87`. This lockstep record promotes only Townlight Inspections and does not promote Townlight Grants, Townlight Procurement, queued modules, the full suite, live cross-module records exchange, or macOS lifecycle certification.

For the Townlight Code v1.0.8 city-core release car:

| Repo | PR | Package version | Townlight Core pin |
|---|---:|---:|---|
| CivicSuite/civiccode | #70 | 1.0.8 | `civiccore-1.2.0-py3-none-any.whl#sha256=a94ce958e36fb03c8d961e4db4672ce5bcfa25765c57d75886e999cf15703ec7` |

Townlight Code v1.0.8 supersedes the earlier v1.0.0 release posture and uses the
published Townlight Core v1.2.0 release wheel. Its own release wheel is
`civiccode-1.0.8-py3-none-any.whl#sha256=88e7842a2c17c171f741d56a1b320d7967990fc0ebbd19b7647b8dfaddb3ccc4`.
For the Townlight Records v1.6.0 B2 Docker secret extraction release:

| Repo | PR | Package version | Townlight Core pin |
|---|---:|---:|---|
| CivicSuite/civicrecords-ai | #76 | 1.6.0 | `civiccore-1.0.1-py3-none-any.whl#sha256=561d7a8f73260d50de79351d330876d2cb3488c0e046a2888e82fe09d1e03969` |

Townlight Records remains on the Townlight Core v1.0.1 recovery pin; the B2 release did not move the Townlight Core pin.

For the Townlight Records v1.6.1 ingestion worker event-loop recovery patch:

| Repo | PR | Package version | Townlight Core pin |
|---|---:|---:|---|
| CivicSuite/civicrecords-ai | #84 | 1.6.1 | `civiccore-1.0.1-py3-none-any.whl#sha256=561d7a8f73260d50de79351d330876d2cb3488c0e046a2888e82fe09d1e03969` |

Townlight Records remains on the Townlight Core v1.0.1 recovery pin; the v1.6.1 patch did not move the Townlight Core pin.

For the Clerk-Core City Release setup:

| Repo | PR | Package version | Townlight Core pin |
|---|---:|---:|---|
| CivicSuite/civicregwatch | n/a | planned, no runtime repo | n/a |
| CivicSuite/civicapi | n/a | planned, no runtime repo | n/a |

Townlight Regulatory Watch and Townlight API are spec/planning entries only. This umbrella change records them as planned, non-selectable installer modules and does not move any downstream package pin.

For the Clerk-Core installed workflow proof:

| Repo | PR | Package version | Townlight Core pin |
|---|---:|---:|---|
| CivicSuite/civicrecords-ai | n/a | 1.6.1 | `civiccore-1.0.1-py3-none-any.whl#sha256=561d7a8f73260d50de79351d330876d2cb3488c0e046a2888e82fe09d1e03969` |
| CivicSuite/civicclerk | n/a | 1.0.1 | `civiccore-1.0.1-py3-none-any.whl#sha256=561d7a8f73260d50de79351d330876d2cb3488c0e046a2888e82fe09d1e03969` |

No downstream module pin moved for this slice. The umbrella installer proof now exercises the installed starter profile's Townlight Records request/search-surface/review/response path and Townlight Meetings agenda/packet/minutes/vote/notice/archive path, but it does not promote either module to a new release label and does not claim live cross-module record exchange.

For the Clerk-Core beta.4 release package:

| Repo | PR | Package version | Townlight Core pin |
|---|---:|---:|---|
| CivicSuite/civicrecords-ai | n/a | 1.6.1 | `civiccore-1.0.1-py3-none-any.whl#sha256=561d7a8f73260d50de79351d330876d2cb3488c0e046a2888e82fe09d1e03969` |
| CivicSuite/civicclerk | n/a | 1.0.1 | `civiccore-1.0.1-py3-none-any.whl#sha256=561d7a8f73260d50de79351d330876d2cb3488c0e046a2888e82fe09d1e03969` |

No downstream module pin moves for beta.4. The current umbrella release tag is
`installer-clerk-core-v0.1.0-beta.4`; it supersedes beta.3 without rewriting the
public beta.3 tag. The generated SHA256 artifacts are published on the GitHub
release. This remains an unsigned OSS beta outside-test
artifact, not a procurement-ready or city-ready release.

The matching umbrella truth files are:

- `docs/CivicSuiteUnifiedSpec.md`
- `docs/release-recovery-status.md`
- `docs/compatibility/index.md`
- `scripts/verify-suite-state.py`
- `installer/modules.json`
- `CHANGELOG.md`

For the Clerk-Core public-use readiness gate:

| Repo | PR | Package version | Townlight Core pin |
|---|---:|---:|---|
| CivicSuite/civicrecords-ai | n/a | 1.6.1 | `civiccore-1.0.1-py3-none-any.whl#sha256=561d7a8f73260d50de79351d330876d2cb3488c0e046a2888e82fe09d1e03969` |
| CivicSuite/civicclerk | n/a | 1.0.1 | `civiccore-1.0.1-py3-none-any.whl#sha256=561d7a8f73260d50de79351d330876d2cb3488c0e046a2888e82fe09d1e03969` |

No downstream module pin moves for the public-use readiness gate. This umbrella
change records the promotion blocker for moving beyond beta.4; it does not
promote Townlight Records, Townlight Meetings, Townlight Core, or the suite installer to a new
release label.

For the Clerk-Core installed route/state matrix evidence:

| Repo | PR | Package version | Townlight Core pin |
|---|---:|---:|---|
| CivicSuite/civicrecords-ai | n/a | 1.6.1 | `civiccore-1.0.1-py3-none-any.whl#sha256=561d7a8f73260d50de79351d330876d2cb3488c0e046a2888e82fe09d1e03969` |
| CivicSuite/civicclerk | n/a | 1.0.1 | `civiccore-1.0.1-py3-none-any.whl#sha256=561d7a8f73260d50de79351d330876d2cb3488c0e046a2888e82fe09d1e03969` |

No downstream module pin moves for the route/state matrix evidence. This
umbrella change recorded installed-stack QA and adversarial local integration
evidence for the then-RED public-use gate; it did not promote any module or
installer artifact to a new release label.

For the Clerk-Core public-use starter release:

| Repo | PR | Package version | Townlight Core pin |
|---|---:|---:|---|
| CivicSuite/civicrecords-ai | n/a | 1.6.1 | `civiccore-1.0.1-py3-none-any.whl#sha256=561d7a8f73260d50de79351d330876d2cb3488c0e046a2888e82fe09d1e03969` |
| CivicSuite/civicclerk | #161 | 1.0.1 | `civiccore-1.0.1-py3-none-any.whl#sha256=561d7a8f73260d50de79351d330876d2cb3488c0e046a2888e82fe09d1e03969` |

No downstream module pin moves for the Clerk-Core public-use starter release.
The umbrella installer tag is `installer-clerk-core-v0.1.0`. The release covers
only Townlight Core, Townlight Records, Townlight Meetings, and the `clerk-core` installer
profile. It does not promote queued modules or claim full-suite readiness,
procurement readiness, production hosting certification, airgap readiness, live
cross-module records exchange, or macOS lifecycle certification.

For the Townlight Code v1.0.0 public-use module release:

| Repo | PR | Package version | Townlight Core pin |
|---|---:|---:|---|
| CivicSuite/civiccode | #56, #57 | 1.0.0 | `civiccore-1.1.0-py3-none-any.whl#sha256=3ab146f4fea2ae99640d5b1b013be1a9676de5f91b783eaeaa913043a2ae2b87` |

Townlight Code is the first post-starter active module to complete source release and
suite installer/module-selection truth reconciliation. The repaired `v1.0.0`
tag peels to `cb5f23eb437863b602df2ba2825bb72fd26e1154`; release workflow run
`26219395141` published the wheel, sdist, SHA256SUMS, release attestation, and
attestation bundle. This promotes Townlight Code only. It does not promote queued
modules, the full suite, procurement readiness, production hosting
certification, airgap readiness, live cross-module records exchange, or macOS
lifecycle certification.

For the Townlight Access v1.0.0 public-use module release:

| Repo | PR | Package version | Townlight Core pin |
|---|---:|---:|---|
| CivicSuite/civicaccess | #6 | 1.0.0 | `civiccore-1.1.0-py3-none-any.whl#sha256=3ab146f4fea2ae99640d5b1b013be1a9676de5f91b783eaeaa913043a2ae2b87` |

Townlight Access completed source release and suite installer/module-selection truth
reconciliation. The `v1.0.0` tag peels to
`e29e701d96817a1aaca053ae8979851d9fb9dc51`; GitHub release assets include the
wheel, sdist, and SHA256SUMS. This promotes Townlight Access only. It does not
promote queued modules, the full suite, procurement readiness, production
hosting certification, airgap readiness, live cross-module records exchange, or
macOS lifecycle certification.

