<!-- OEMUnlocker by Realslow.7 - thank you for your fix! Never put your VIN or DS1 Wi-Fi password in a PR. -->

## What this changes

<!-- What was wrong, what you changed, which files. -->

## Car it was tested on

- Car model:
- Model year:
- Body (C7 / C7.5):
- MMI train / version (e.g. `MHI2_US_AU57x_K3341_MU1426`):
- Audi connect (yes / no):
- Other options that matter (heated wheel, HUD, air suspension, smartphone interface, virtual cockpit, DS1):

## How it was tested

- [ ] Installed on the car (route: auto-run / software update / green menu); result line of the install log:
- [ ] Checked after an MMI restart and a drive cycle
- [ ] Uninstalled once (`OEMU_UNINSTALL_OK`) - if not, say why
- [ ] `py -3 installer/tests/run_all.py` passes (or: which tests were skipped)
- [ ] `py -3 unit/build_jar.py` (only if Java under `unit/` or `cockpit/` changed)
- [ ] `shared/hardware_status.json` updated and `py -3 tools/make_status_table.py` run (only if a status changed)

What worked / what did not:

## Checklist

- [ ] Every new or changed source file keeps the header `OEMUnlocker — (c) Realslow.7 — 7.wolslaeR`
- [ ] No Audi files (pictures, fonts, texts, kzb, jars, firmware), no third-party code whose licence does not allow it
- [ ] No VIN, Wi-Fi password, unit backup or private photo in the PR
- [ ] I agree that Realslow.7 may use, change and publish this contribution as part of OEMUnlocker (CONTRIBUTING.md)
