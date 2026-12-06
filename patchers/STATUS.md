# Patchers team — STATUS (2026-12-05, after user decision)

<!-- OEMUnlocker — (c) Realslow.7 — 7.wolslaeR -->

## User decisions (2026-12-05)

1. M.I.B. is **not bundled**. The Patchers page sends users to the M.I.B. GitHub releases page. OEMUnlocker checks their
   download and writes `addFecs.txt` for their train.
2. Downloads approved for: the latest M.I.B. release, pre-patched ifs-root packages for our three trains, and the M.I.B.
   wiki/ExceptionList pages.

## Done

- `reference/M.I.B._More-Incredible-Bash-3.6.0/` (+ `.sha256`, 236 files) and `reference/mib2-toolbox-4.1A/`
  (+ `.sha256`, 262 files): unchanged copies, moved here from the old `vendor/`. **Not shipped**, never on a card. The
  user's private M.I.B. `backup/MU1426-…` data was never copied.
- `downloads/` (see `downloads/SOURCES.md`): M.I.B. **V3.8.0** source zip (latest, 2026-10-07), a per-file sha256 list for
  the app's check (318 files), and 5 wiki pages including ExceptionList-BUG. Nothing was executed and nothing was put on
  a card. The zip was unpacked only in scratch, to read it.
- V3.8.0 checked against our tooling:
  - FEC List.pdf, compatibility table and LICENSE are byte-identical to 3.6.0.
  - addfec v0.3.6 keeps the same container format, so `fec_tool.py` stays valid.
  - New: addfec falls back to its own brand/region list (Audi ER list is longer, includes ICC 00070400). So we always
    write the patch-folder `addFecs.txt`.
  - New: `fecel -el` restores the stock EL on its own.
- `CATALOG.json/.md` and `LICENSES/index.json`: M.I.B. is now an external-link entry (download URL, version 3.8.0,
  licence, credits, verify list). The jilleb toolbox is reference only.
- `FEC.json/.md`: per-train patch status, the user steps (download → verify → patch folder → addFecs.txt → install →
  Patch ifs-root → keep backup → check), and the 3.8.0 notes.
- `GPL_NOTES.md`: we no longer distribute M.I.B., so no GPL source duties apply; the rules for keeping `reference/` and
  `downloads/` internal.
- `THIRD_PARTY_RISKS.md` updated. `tools/fec_tool.py` unchanged in behaviour.

## Blocked

- **Pre-patched ifs-root for K3341 MU1426, K3324_1 MU0925, K3663 MU1425: not obtained.** They are not in the M.I.B.
  release or on GitHub. The official collection https://mib.mibsolution.one (and mibsolution.one, wiki.mibsolution.one)
  returned HTTP 530 (Cloudflare origin down). The wiki's mirror mibwiki.one gave Cloudflare error 1033. These are site
  outages, not bot checks; nothing was worked around. Until a patch exists, the FEC feature can't work on a car
  (`BUILT_UNTESTED`).

## To do

- Retry mib.mibsolution.one later (approval already given). When a package comes, record it in SOURCES.md, check that
  the file name `MU<nnnn>-ifs-root-part2-0x00<offset>-<size>.ifs` matches the train/MU, and set `patch_available` in
  FEC.json.
- Confirm the exact train string of a K3324 unit (`K3324` vs `K3324_1`) for the patch folder name.
- App team: Patchers page from `LICENSES/index.json`; FEC flow per FEC.md §8 (verify with
  `downloads/github/…V3.8.0.files.sha256`, write addFecs.txt with `tools/fec_tool.py`).

## Contract questions

1. FEC adding is not a `plan.txt` op. Proposal: hw_status entry `fec_via_mib` = BUILT_UNTESTED in
   `shared/hardware_status.json` (coordinator).
2. `reference/` and `downloads/` must be excluded from every release artefact. The installer/app teams should add an
   exclusion rule.

## Needs approval

- Nothing new. (GNU/librsync sources dropped: not needed now that we don't redistribute M.I.B.)
