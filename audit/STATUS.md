# audit/ STATUS (Truth-audit team)

OEMUnlocker — (c) Realslow.7 — 7.wolslaeR

## Done (2026-12-05)
- `TRUTH_TABLE.md` and `truth_table.json`: 69 items (mods, screens, issues, package hygiene). Each item has the sandbox source and its type, whether v101 installs it, the status per car (RS7 / customer S6 / S7), evidence, and whether the evidence is older than v101.
- `hardware_status.json`: first version of the contract section 5 registry (same 69 ids). `items_sha256` = sha256("7.wolslaeR" + canonical items JSON). The coordinator moves it to `shared/`.
- `KNOWN_ISSUES.md`: open, closed (not possible), unconfirmed, and package/process issues.
- `SANDBOX_DIVERGENCES.md`: 44 concrete file:line divergences, the sandbox-only "fixed" claims, and photo-vs-sandbox mismatches.
- `tools/gen_truth.py`: makes all three tables from one data list. Edit the list and rerun: `python -I tools/gen_truth.py <audit dir>`.
- Sources: PROJECT_STATUS.md (read in full), memory notes, every car log folder, 23 photos, the sandbox code, the v101 package and the Java source. Reader notes are in scratch `...\scratchpad\audit\{history_findings,car_evidence,sandbox_findings}.md`.

## In progress
- none

## Blocked
- none

## Contract questions
1. Section 5 does not say what the statuses mean for an *issue*. I used: issue `BROKEN_ON_CAR` = still present on the car, even when a fix is built but not car-confirmed; `VERIFIED_ON_CAR` = fix confirmed. This is written in `hardware_status.json` "meaning_for_issues". Please confirm.
2. Partly verified items: per-car status is in `per_car`, and the top-level status is the best car result for the feature. Should the emulator badge use the status for the profile's car? (Recommended: yes.)
3. Rule 4 conflict: the only DS1 Wi-Fi path that works needs SSID + password on the card, and in-app join restarts the DS1. Proposal: the app writes the password only into the user's own exported card, never into a shared or public package.
4. Cockpit: the only path seen working on a car uses the upstream stream-player and libgal_hook (rule 3). The rebuild's cockpit therefore starts with no car status. `mod.cockpit_gauges` VERIFIED refers to the old implementation only.

## Needs approval
- none

## Open points for a later pass
- The S7 log used is outside Mib Mods (`(private path)`). Copy it in if it should be kept.
- Confirm a customer's air ride (11-30 card AIR_RIDE=1, v101 AIR_RIDE=0) and Audi connect coding (decides tile vs button).
- Next car test checklist (v101 on the S6): reboot without a card, Setup MMI Customize Car line, MENU tile, Wi-Fi join with the baked password, page load time.

## 2026-12-06 (coordinator, user's car facts round 2)
- gen_truth.py data updated and rerun (74 items): mod.ds1_app / mod.menu_tile / mod.touchpad_fields / mod.touchpad_popup / issue.popups_refused / new mod.star_button VERIFIED_ON_CAR; new mod.heated_wheel_button + mod.button_teach BUILT_UNTESTED; issue.star_heated_wheel BUILT_UNTESTED (current build untested); issue.menu_labels_shifted_no_connect reworded (all labels, only no-connect cars), still BROKEN_ON_CAR with mod.menu_tile_twin_layout BUILT_UNTESTED. mod.button_customization split into mod.star_button / mod.heated_wheel_button / mod.button_teach. KNOWN_ISSUES.md edited by hand to match. shared/hardware_status.json = audit/hardware_status.json (items_sha256 checked).
