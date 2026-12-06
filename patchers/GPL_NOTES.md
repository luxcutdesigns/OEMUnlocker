# M.I.B. (GPLv2) and OEMUnlocker — plain terms

<!-- OEMUnlocker — (c) Realslow.7 — 7.wolslaeR -->

This is not legal advice.

## Decision (user, 2026-12-05)

OEMUnlocker does **not** bundle or redistribute M.I.B. Users download it themselves from
https://github.com/Mr-MIBonk/M.I.B._More-Incredible-Bash/releases. OEMUnlocker then:
- checks the user's files against our sha256 list (`downloads/github/M.I.B._More-Incredible-Bash-V3.8.0.files.sha256`);
- writes one data file M.I.B. documents as input: `patches/<TRAIN>_<MU>_PATCH/addFecs.txt`.

## What that means under the GPL

- **We are not a distributor of M.I.B.**, so the GPL duties on distributors do not apply to us: no source offer, no
  licence copy, and no source for the GNU sed/gzip, librsync or MicroPython binaries inside it (§1–§3 apply to whoever
  conveys copies). The user gets M.I.B. straight from its authors, with its LICENSE.
- Our app is a separate program. It doesn't contain, link or modify M.I.B. code, so the GPL doesn't reach our code.
  Writing an input file that M.I.B. reads is ordinary use, which the GPL doesn't restrict (§0: "running the Program is
  not restricted").
- `reference/M.I.B._More-Incredible-Bash-3.6.0/` and `downloads/github/` are internal copies for reading. **If they are
  ever published** (in an installer, a repo or a website), the duties come back: licence text, notices left intact,
  source for the binaries. So keep them out of every release artefact.

## What we still do (courtesy and contract §6)

1. The Patchers page shows the name, version, authors (MIBonk, MIB-Wiki, contributors), GPL-2.0-or-later, the full GPLv2
   text (`LICENSES/mib-more-incredible-bash-3.6.0.GPL-2.0.txt`, identical to the 3.8.0 LICENSE) and the GitHub link.
2. We show M.I.B.'s own cautions (power loss bricks the unit, no warranty) before the user starts the FEC flow.
3. We respect the authors' wish "NOT FOR COMMERCIAL USE": OEMUnlocker is free, and no paid feature depends on M.I.B.
4. We never present M.I.B. as our work. The app says "M.I.B. by MIBonk & MIB-Wiki".
5. No extra restrictions: the app never locks M.I.B. usage to a VIN or a licence.
