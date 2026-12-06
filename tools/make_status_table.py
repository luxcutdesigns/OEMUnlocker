# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Make the mod status tables of README.md and docs/STATUS.md from shared/hardware_status.json.

  py -3 tools/make_status_table.py          rewrites the part of README.md between the status markers + docs/STATUS.md
  py -3 tools/make_status_table.py --check  exit 1 if README.md / docs/STATUS.md are out of date
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MARK = "7.wolslaeR"
REG = os.path.join(ROOT, "shared", "hardware_status.json")
README = os.path.join(ROOT, "README.md")
STATUS_MD = os.path.join(ROOT, "docs", "STATUS.md")
BEGIN, END = "<!-- status-table:begin (made by tools/make_status_table.py) -->", "<!-- status-table:end -->"
LABEL = {"VERIFIED_ON_CAR": "Verified", "BUILT_UNTESTED": "Untested", "BROKEN_ON_CAR": "Broken",
         "NOT_POSSIBLE": "Not possible", "SANDBOX_ONLY": "Preview only"}
ORDER = ["VERIFIED_ON_CAR", "BUILT_UNTESTED", "BROKEN_ON_CAR", "NOT_POSSIBLE", "SANDBOX_ONLY"]
TRAINS = [
    ("MHI2_US_AU57x_K3341", "MHI2 High, North America", "Supported. Reference train: the emulator and most work were made on it."),
    ("MHI2_US_AU57x_K3324", "MHI2 High, North America", "Supported. Profile tools checked; not tested on a car with OEMUnlocker yet."),
    ("MHI2_ER_AU57x_K3663", "MHI2 High, Europe / RoW", "Supported. Profile tools checked; not tested on a car yet (17 languages)."),
    ("HN+R_US_AU_K0942", "MMI 3G+", "Not yet (coming later)."),
    ("other MHI2 trains", "MHI2 High", "Add your firmware and try; please report (see CONTRIBUTING.md)."),
]


# the registry keeps what the car showed with the earlier packages; where the release ships a NEW way of doing it
# (ARCHITECTURE.md section 8), the README shows the release's status
RELEASE_OVERRIDE = {
    "mod.cockpit_gauges": ("BUILT_UNTESTED", "Only the old third-party player path was seen working on a car; "
                           "OEMUnlocker's own cockpit path is built and untested."),
}


def esc(s):
    return str(s).replace("|", "\\|").replace("\n", " ")


def load():
    with open(REG, encoding="utf-8") as f:
        return json.load(f)["items"]


def table(items, kinds):
    rows = [(k, v) for k, v in items.items() if v.get("kind") in kinds]
    st = lambda k, v: RELEASE_OVERRIDE.get(k, (v["status"],))[0]  # noqa: E731
    rows.sort(key=lambda kv: (ORDER.index(st(*kv)) if st(*kv) in ORDER else 9, kv[0]))
    out = ["| Mod | Status | What the car does |", "|---|---|---|"]
    for k, v in rows:
        st, note = RELEASE_OVERRIDE.get(k, (v["status"], v.get("what_the_car_does") or ""))
        out.append("| %s | **%s** | %s |" % (esc(v["title"]), LABEL.get(st, st), esc(note)[:220]))
    return "\n".join(out)


def counts(items, kinds):
    c = {}
    for k, v in items.items():
        if v.get("kind") in kinds:
            s = RELEASE_OVERRIDE.get(k, (v["status"],))[0]
            c[s] = c.get(s, 0) + 1
    return ", ".join("%d %s" % (c[s], LABEL[s]) for s in ORDER if c.get(s))


def readme_block(items):
    trains = ["| MMI train | Platform | OEMUnlocker |", "|---|---|---|"] + ["| `%s` | %s | %s |" % t for t in TRAINS]
    return "\n".join([
        BEGIN,
        "",
        "### Supported MMI versions (trains)",
        "",
        *trains,
        "",
        "### Mods (%s)" % counts(items, ("mod", "screen")),
        "",
        "**Verified** = seen working on at least one real car. **Untested** = built, never confirmed on a car. "
        "**Broken** = known not to work on a car. **Not possible** = the MMI cannot do it. "
        "**Preview only** = shown in the emulator, never exported.",
        "",
        "Important: \"Verified\" means the feature was seen working on a real car with an earlier, private OEMUnlocker "
        "package. This public release has a rebuilt runtime and installer, so **every card it makes is still a test**: "
        "start with one small change (see docs/TESTING.md) and report back.",
        "",
        table(items, ("mod", "screen")),
        "",
        "Known open issues (%s): see [docs/STATUS.md](docs/STATUS.md)." % counts(items, ("issue", "hygiene")),
        "",
        END])


def status_md(items):
    return "\n".join([
        "<!-- OEMUnlocker — (c) Realslow.7 — 7.wolslaeR -->",
        "# OEMUnlocker status (made from shared/hardware_status.json)",
        "",
        "Made by `tools/make_status_table.py`. Do not edit by hand: change `shared/hardware_status.json` "
        "(through a car test report, see [TESTING.md](TESTING.md)) and run the tool again.",
        "",
        "## Mods",
        "",
        table(items, ("mod", "screen")),
        "",
        "## Known issues",
        "",
        "An issue stays **Broken** until a car log or a car test confirms the fix.",
        "",
        table(items, ("issue", "hygiene")).replace("| Mod |", "| Issue |", 1),
        ""])


def main():
    items = load()
    with open(README, encoding="utf-8") as f:
        rd = f.read()
    if BEGIN not in rd or END not in rd:
        sys.exit("README.md has no status markers")
    new_rd = rd[:rd.index(BEGIN)] + readme_block(items) + rd[rd.index(END) + len(END):]
    new_st = status_md(items)
    if "--check" in sys.argv:
        old_st = open(STATUS_MD, encoding="utf-8").read() if os.path.isfile(STATUS_MD) else ""
        sys.exit(0 if (new_rd == rd and new_st == old_st) else 1)
    with open(README, "w", encoding="utf-8", newline="\n") as f:
        f.write(new_rd)
    os.makedirs(os.path.dirname(STATUS_MD), exist_ok=True)
    with open(STATUS_MD, "w", encoding="utf-8", newline="\n") as f:
        f.write(new_st)
    print("README.md and docs/STATUS.md updated (%d registry items)" % len(items))


if __name__ == "__main__":
    main()
