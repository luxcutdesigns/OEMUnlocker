# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Virtual installer: installer/PLAN_OPS.md applied to a virtual unit, with the same semantics as unit/install.sh.

A virtual unit is a folder <root> where unit path /mnt/app/x is <root>/mnt/app/x and the train is read from
<root>/net/rcc/dev/shmem/version.txt (or <root>/dev/shmem/version.txt, or --train).

    py -3 virtual_install.py {install|uninstall|status|auto} --root <virtual unit> --card <card root> [--train T]

Exit codes as install.sh: 0 ok, 1 refused, 2 failed and rolled back, 3 failed and undo incomplete,
9 = test stop (OEMU_FAIL_AT=K<n>). OEMU_FAIL_AT / fail_at: <n> fail before op n, B<n> fail before backing up
target n, K<n> stop dead after op n. Mode bits are not modelled (Windows); the shell side is checked for those.
"""
import argparse
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import oemuplan as op  # noqa: E402

MARK = op.MARK
LSD = op.LSD_SH
ANCHOR = op.LSD_ANCHOR
LAUNCH = op.LSD_LAUNCH
RUNTIME_STATE = op.RUNTIME_STATE
SPLASH_DIR = op.SPLASH_DIR.rstrip("/")
BOOTP = op.BOOT_SPLASH                    # the startup animation's boot copy (PLAN_OPS.md section 15)


class Fail(Exception):
    pass


class Stop(Exception):
    """OEMU_FAIL_AT=K<n>: simulated power loss."""


def make_virtual_unit(fw_app_root, dest_root, files=None, train=None, boot_splash=None):
    """Fresh virtual unit at dest_root from a firmware profile's /mnt/app (FwProfile.app_root, or a folder that
    holds mnt/app). files = unit paths to copy (default: all). Writes version.txt when train is known (argument,
    or the profile.json next to the profile's unit/ folder).
    boot_splash: the boot copy /mnt/persist/var/splash.canim the display manager plays (PLAN_OPS.md section 15), as
    a stock .canim name of the splashscreen folder (the one the car's coding / model uses, e.g. carmodels startup),
    False = none. Default: the first splashscreen .canim in files (the planner's default target is the car model's
    own animation), else AudiMIBHigh_SUA_Generic.canim when the whole /mnt/app is copied."""
    src = fw_app_root
    if os.path.isdir(os.path.join(src, "mnt", "app")):
        src = os.path.join(src, "mnt", "app")
    if train is None:
        pj = os.path.join(src, "..", "..", "..", "profile.json")
        if os.path.isfile(pj):
            import json
            with open(pj, encoding="utf-8") as f:
                train = json.load(f).get("train")
    if os.path.exists(dest_root):
        shutil.rmtree(dest_root)
    app = os.path.join(dest_root, "mnt", "app")
    os.makedirs(app)
    if files is None:
        shutil.copytree(src, app, dirs_exist_ok=True)
    else:
        for up in files:
            if not up.startswith("/mnt/app/"):
                raise ValueError(f"not a /mnt/app path: {up}")
            rel = up[len("/mnt/app/"):]
            d = os.path.join(app, *rel.split("/"))
            os.makedirs(os.path.dirname(d), exist_ok=True)
            shutil.copy2(os.path.join(src, *rel.split("/")), d)
    if boot_splash is None:
        names = [f[len(SPLASH_DIR) + 1:] for f in (files or []) if f.startswith(SPLASH_DIR + "/")
                 and op.SPLASH_NAME_RE.match(f[len(SPLASH_DIR) + 1:])]
        boot_splash = names[0] if names else ("AudiMIBHigh_SUA_Generic.canim" if files is None else False)
    if boot_splash:
        bs = os.path.join(src, *SPLASH_DIR[len("/mnt/app/"):].split("/"), boot_splash)
        if os.path.isfile(bs):
            pd = os.path.join(dest_root, *BOOTP.lstrip("/").split("/")[:-1])
            os.makedirs(pd, exist_ok=True)
            shutil.copyfile(bs, os.path.join(pd, BOOTP.rsplit("/", 1)[1]))
    if train:
        vd = os.path.join(dest_root, "net", "rcc", "dev", "shmem")
        os.makedirs(vd)
        with open(os.path.join(vd, "version.txt"), "w", newline="\n") as f:
            f.write(f"Current train = '{train}'\n")
    return dest_root


NL = chr(10)


class Run:
    def __init__(self, root, card, train=None, fail_at=None):
        self.root = os.path.abspath(root)
        self.card = os.path.abspath(card)
        self.train = train
        self.fail_at = fail_at if fail_at is not None else os.environ.get("OEMU_FAIL_AT", "")
        self.od = os.path.join(self.card, "oemunlocker")
        self.plan = os.path.join(self.od, "plan.txt")
        self.st = self.u(op.STATE_DIR)
        self.bk = os.path.join(self.st, "backup")
        self.idx = os.path.join(self.st, "backup.idx")
        self.jr = os.path.join(self.st, "journal")
        self.inst = os.path.join(self.st, "installed.txt")
        self.ap = os.path.join(self.st, "addon_prev")          # add-on run: current files of targets in backup.idx
        self.pidx = os.path.join(self.st, "addon_prev.idx")
        self.addons = os.path.join(self.st, "addons")
        self.addon = None                                       # ADDON name (PLAN_OPS.md section 13)
        self.idx_n = 0
        self.rt = self.u(RUNTIME_STATE)
        self.lines = []
        self.log_path = None
        self.dbg = None
        self.mig_incomplete = False
        self.mig_seen = False          # any MIG op of this run found a trace of the old mod (install.sh MIG_SEEN)
        self.archived = set()
        self.bsd = os.path.join(self.st, "bootsplash")          # boot copy state (PLAN_OPS.md section 15)
        self.bsi = os.path.join(self.st, "bootsplash.txt")
        self.boot = None                                        # (target, card src, size) of the plan's BOOTSPLASH
        self.bs_do, self.bs_match, self.bs_why = None, "-", ""

    # ---- paths and logs
    def u(self, p):
        return os.path.join(self.root, *p.lstrip("/").split("/"))

    def b(self, p):
        return os.path.join(self.bk, *p.lstrip("/").split("/"))

    def a(self, p):
        return os.path.join(self.ap, *p.lstrip("/").split("/"))

    def c(self, p):
        return os.path.join(self.od, "backup", *p.lstrip("/").split("/"))

    def log(self, s):
        self.lines.append(s)
        for path in (self.log_path, self.dbg):
            if path:
                try:
                    with open(path, "a", newline="\n") as f:
                        f.write(s + "\n")
                except OSError:
                    pass

    def open_log(self, mode):
        d = os.path.join(self.od, "logs")
        try:
            os.makedirs(d, exist_ok=True)
            n = 1
            while os.path.isfile(os.path.join(d, f"{mode}_{n}.txt")):
                n += 1
            self.log_path = os.path.join(d, f"{mode}_{n}.txt")
            open(self.log_path, "w").close()
        except OSError:
            self.log_path = None
        if os.path.isfile(os.path.join(self.card, "DEBUG_LOGS.txt")):
            self.dbg = os.path.join(self.root, "tmp", "oemunlocker_debug.txt")
        self.log(f"OEMUnlocker virtual installer card/1 - {MARK}")
        self.log(f"mode {mode}, card {self.card}")

    # ---- small helpers
    @staticmethod
    def size(path):
        return os.path.getsize(path) if os.path.isfile(path) else None

    def copy_checked(self, src, dst, size):
        tmp = dst + ".oemu_tmp"
        self.rm(tmp)
        try:
            shutil.copy2(src, tmp)
        except OSError:
            self.rm(tmp)
            raise Fail(f"copy failed: {src}")
        if self.size(tmp) != size:
            self.rm(tmp)
            raise Fail(f"short copy: {dst}")
        os.replace(tmp, dst)

    @staticmethod
    def rm(path):
        if os.path.isfile(path):
            os.remove(path)

    def fault(self, tag):
        if self.fail_at and self.fail_at == tag:
            raise Fail(f"injected failure at {tag}")

    def read_idx(self):
        if not os.path.isfile(self.idx):
            return []
        with open(self.idx, newline="") as f:
            return [tuple(l.split("\t")) for l in f.read().split("\n") if l]

    def idx_get(self, p):
        k = s = None
        for e in self.read_idx():
            if e[1] == p:
                k, s = e[0], e[2]
        return k, s

    def idx_add(self, kind, p, s):
        with open(self.idx, "a", newline="\n") as f:
            f.write(f"{kind}\t{p}\t{s}\n")

    def read_train(self):
        if self.train:
            return self.train
        for vf in (self.u("/net/rcc/dev/shmem/version.txt"), self.u("/dev/shmem/version.txt")):
            if os.path.isfile(vf):
                with open(vf, encoding="latin-1", newline="") as f:
                    for line in f.read().split("\n"):
                        if "Current train" in line:
                            v = line.split("=", 1)[1] if "=" in line else ""
                            return "".join(ch for ch in v if ch.isascii() and (ch.isalnum() or ch in "._-"))
        return ""

    # ---- undo
    def restore_entry(self, kind, p, s):
        self.rm(self.u(p) + ".oemu_tmp")
        if kind == "FILE":
            if not os.path.isfile(self.b(p)):
                raise Fail(f"backup missing: {p}")
            self.copy_checked(self.b(p), self.u(p), int(s))
            self.log(f"restored {p}")
        elif kind == "ABSENT":
            self.rm(self.u(p))
            self.log(f"removed {p}")

    def drop_backup(self, p):
        """Unit backup copy of p gone, and the backup/ folders left empty (install.sh drop_backup)."""
        self.rm(self.b(p))
        d = os.path.dirname(self.b(p))
        while os.path.normcase(d) != os.path.normcase(self.bk):
            try:
                os.rmdir(d)
            except OSError:
                break
            d = os.path.dirname(d)

    def addon_undo(self, n):
        """Undo an add-on run (PLAN_OPS.md section 13), never the earlier install. False = incomplete."""
        if not os.path.isdir(self.st):
            return True
        ok = True
        prev = []
        if os.path.isfile(self.pidx):
            with open(self.pidx, newline="") as f:
                prev = [tuple(l.split("\t")) for l in f.read().split("\n") if l]
        for k, p, s in prev:
            self.rm(self.u(p) + ".oemu_tmp")
            try:
                if k == "PREV":
                    if not os.path.isfile(self.a(p)):
                        raise Fail(f"add-on copy missing: {p}")
                    self.copy_checked(self.a(p), self.u(p), int(s))
                    self.log(f"put back {p}")
                elif k == "PREVABSENT":
                    self.rm(self.u(p))
                    self.log(f"removed {p}")
            except (Fail, OSError) as e:
                self.log(f"UNDO ERROR: {e}")
                ok = False
        entries = self.read_idx()
        tail = list(reversed(entries[n:]))
        dropf = []
        for k, p, s in tail:
            if k != "DIR":
                try:
                    self.restore_entry(k, p, s)
                    if k == "FILE":
                        dropf.append(p)
                except (Fail, OSError) as e:
                    self.log(f"UNDO ERROR: {e}")
                    ok = False
        keepd = []
        for k, p, s in tail:
            if k == "DIR" and os.path.isdir(self.u(p)):
                try:
                    os.rmdir(self.u(p))
                    self.log(f"removed folder {p}")
                except OSError:
                    self.log(f"folder left (not empty): {p}")
                    keepd.insert(0, (k, p, s))
        if not ok:
            return False
        if os.path.isfile(self.idx):
            with open(self.idx + ".oemu_tmp", "w", newline="\n") as f:
                for k, p, s in entries[:n] + keepd:
                    f.write(f"{k}\t{p}\t{s}\n")
            os.replace(self.idx + ".oemu_tmp", self.idx)
        for p in dropf:
            self.drop_backup(p)
        if os.path.isdir(self.ap):
            shutil.rmtree(self.ap)
        self.rm(self.pidx)
        self.rm(self.jr)
        if os.path.isdir(self.addons):
            try:
                os.rmdir(self.addons)
            except OSError:
                pass
        if not self.read_idx() and not os.path.isfile(self.inst) and not os.path.isdir(self.addons) \
                and not os.path.isfile(self.bsi):
            shutil.rmtree(self.st)
            self.log("nothing installed is left: removed /mnt/app/oemunlocker")
        return True

    def undo_journal(self):
        """Undo an interrupted run as its journal says ("addon <n>" = add-on undo, else UNDO ALL)."""
        with open(self.jr, newline="") as f:
            w = f.read().split()
        if w and w[0] == "addon":
            if len(w) > 1 and w[1].isdigit() and w[1].isascii():
                self.log("journal: an add-on run was interrupted, undoing only the add-on")
                return self.addon_undo(int(w[1]))
            self.log("journal: bad add-on line count, undoing all")
        return self.undo_all()

    def undo_all(self):
        if not os.path.isdir(self.st):
            return True
        ok = True
        rev = list(reversed(self.read_idx()))
        for k, p, s in rev:
            if k != "DIR":
                try:
                    self.restore_entry(k, p, s)
                except (Fail, OSError) as e:
                    self.log(f"UNDO ERROR: {e}")
                    ok = False
        for k, p, s in rev:
            if k == "DIR" and os.path.isdir(self.u(p)):
                try:
                    os.rmdir(self.u(p))
                    self.log(f"removed folder {p}")
                except OSError:
                    self.log(f"folder left (not empty): {p}")
        err = self.bs_restore()
        if err:
            self.log(f"UNDO ERROR: {err}")
            ok = False
        if ok:
            shutil.rmtree(self.st)
        return ok

    # ---- plan
    def load_plan(self):
        with open(self.plan, newline="") as f:
            text = f.read()
        if not text.endswith("\n") or "\r" in text:
            raise Fail("plan.txt invalid: line ends")
        rows = [tuple(r.split("\t")) for r in text[:-1].split("\n")]
        if not rows or rows[-1][0] != "SUM" or len(rows[-1]) != 2:
            raise Fail("plan.txt invalid: no SUM line")
        if rows[-1][1] != op.card_sum(rows[:-1]):
            raise Fail("plan.txt checksum does not match")
        self.log("plan.txt checksum OK")
        try:
            header, ops = op.parse_card_plan(text)
        except op.PlanError as e:
            raise Fail(f"plan.txt invalid: {e}")
        self.header, self.ops = header, ops
        self.targets = op.plan_targets(ops)
        self.addon = op.addon_name(ops)
        self.lsd_ents = [l[1][len("/mnt/app"):] for l in ops if l[0] == "LSDJAR"]
        self.boot = op.boot_splash(ops)

    def preflight(self):
        if not os.path.isfile(self.plan):
            raise Fail("no oemunlocker/plan.txt on the card")
        if not os.path.isfile(os.path.join(self.od, "sha256.awk")):
            raise Fail("no oemunlocker/sha256.awk on the card")
        self.load_plan()
        self.log(f"plan build {self.header['BUILD']}, train {self.header['TRAIN']}")
        t = self.read_train()
        if not t:
            raise Fail("cannot read this unit's train (version.txt)")
        self.log(f"unit train {t}")
        if t != self.header["TRAIN"]:
            raise Fail(f"card is for {self.header['TRAIN']}, this unit is {t}")
        need_k, maxput = 8192, 0
        for l in self.ops:
            if l[0] == "PUT":
                sz = self.size(os.path.join(self.od, *l[1].split("/")))
                if sz is None:
                    raise Fail(f"payload missing: {l[1]}")
                if sz != int(l[4]):
                    raise Fail(f"payload {l[1]} is {sz} bytes, plan says {l[4]}")
                maxput = max(maxput, sz)
            elif l[0] == "MIGSTOCK":
                if self.size(os.path.join(self.od, *l[2].split("/"))) != int(l[3]):
                    raise Fail(f"stock file {l[2]} missing or not {l[3]} bytes")
                maxput = max(maxput, int(l[3]))
            elif l[0] == "EXPECT":
                k, s = self.idx_get(l[1])
                e = -1
                if k == "FILE":
                    e = int(s)
                elif k is None and self.size(self.u(l[1])) is not None:
                    e = self.size(self.u(l[1]))
                if e != int(l[2]):
                    if l[3] == "stop":
                        raise Fail(f"EXPECT {l[1]}: size {e}, plan wants {l[2]}")
                    self.log(f"warning: EXPECT {l[1]}: size {e}, plan wants {l[2]}")
        for p in self.targets:
            if self.idx_get(p)[0] is None:
                if os.path.isdir(self.u(p)):
                    raise Fail(f"target is a folder: {p}")
                sz = self.size(self.u(p))
                if sz is not None:
                    need_k += sz // 1024 + 1
            elif self.addon:                      # add-on: the current file is kept in addon_prev/
                sz = self.size(self.u(p))
                if sz is not None:
                    need_k += sz // 1024 + 1
        need_k += maxput // 1024 + 1
        if self.boot:
            need_k += self.boot[2] // 512 + 1026
        try:
            free_k = shutil.disk_usage(self.u("/mnt/app")).free // 1024
            self.log(f"free space {free_k} KB, need {need_k} KB")
            if free_k < need_k:
                raise Fail("not enough free space on /mnt/app")
        except OSError:
            self.log(f"free space unknown (need about {need_k} KB)")

    # ---- P2 migration (PLAN_OPS.md section 9)
    def mig_inc(self, p, why):
        self.mig_incomplete = True
        self.mig_seen = True
        self.log(f"MIGRATE_INCOMPLETE {p} {why}")

    def ours(self, p):
        return any(e[1] == p or e[1].startswith(p + "/") for e in self.read_idx())

    @staticmethod
    def has_text(path, s):
        try:
            with open(path, "rb") as f:
                return any(s.encode("latin-1") in l for l in f.read().split(b"\n"))
        except OSError:
            return False

    @staticmethod
    def tree_size(d):
        n = t = 0
        for dp, dns, fns in os.walk(d):
            for fn in fns:
                n += 1
                t += os.path.getsize(os.path.join(dp, fn))
        return n, t

    def archive(self, p):
        if p in self.archived:
            return True
        cc = os.path.join(self.od, "migrated", *p.lstrip("/").split("/"))
        try:
            os.makedirs(os.path.dirname(cc), exist_ok=True)
            if os.path.isdir(self.u(p)):
                if os.path.isdir(cc):
                    shutil.rmtree(cc)
                shutil.copytree(self.u(p), cc)
                if self.tree_size(self.u(p)) != self.tree_size(cc):
                    return False
            else:
                sz = self.size(self.u(p))
                if self.size(cc) != sz:
                    self.copy_checked(self.u(p), cc, sz)
        except (Fail, OSError):
            return False
        self.archived.add(p)
        return True

    def mig_prep(self, p):
        if self.ours(p):
            self.log(f"migrate: {p} is ours, skipped")
            return False
        if not self.archive(p):
            self.mig_inc(p, "archive copy failed")
            return False
        self.mig_seen = True
        return True

    def mig_del(self, p):
        if os.path.isdir(self.u(p)):
            return self.mig_inc(p, "is a folder")
        if not os.path.isfile(self.u(p)) or not self.mig_prep(p):
            return
        os.remove(self.u(p))
        self.log(f"migrate: removed {p}")

    def mig_glob(self, d, prefix):
        if not os.path.isdir(self.u(d)):
            return
        for n in sorted(os.listdir(self.u(d))):
            if n.startswith(prefix) and os.path.isfile(os.path.join(self.u(d), n)):
                self.mig_del(d + "/" + n)

    def mig_restore(self, p, saved, marker):
        if not os.path.isfile(self.u(p)) or not self.has_text(self.u(p), marker):
            return
        if not os.path.isfile(self.u(saved)):
            return self.mig_inc(p, f"no saved original {saved}")
        if not self.mig_prep(p) or not self.mig_prep(saved):
            return
        try:
            self.copy_checked(self.u(saved), self.u(p), self.size(self.u(saved)))
        except (Fail, OSError) as e:
            return self.mig_inc(p, str(e))
        os.remove(self.u(saved))
        self.log(f"migrate: restored {p} from {saved}")

    def mig_rmdir(self, d, guard):
        if not os.path.isdir(self.u(d)):
            return
        if guard != "-" and self.has_text(self.u(guard), d[len("/mnt/app"):] if d.startswith("/mnt/app") else d):
            return self.mig_inc(d, f"still named in {guard}")
        if not self.mig_prep(d):
            return
        shutil.rmtree(self.u(d))
        self.log(f"migrate: removed folder {d}")

    def mig_lsd(self, name):
        if not os.path.isfile(self.u(LSD)):
            return
        a = 'BOOTCLASSPATH="$BOOTCLASSPATH:/eso/hmi/lsd/jars/' + name + '"'
        b = 'BOOTCLASSPATH="$BOOTCLASSPATH -Xbootclasspath/p:$BASE_DIR/lsd/jars/' + name + '"'
        with open(self.u(LSD), "rb") as f:
            data = f.read().decode("latin-1")
        recs = data.split("\n")
        if data.endswith("\n"):
            recs.pop()
        keep, d, j = [], 0, 0
        for r in recs:
            if r.lstrip(" \t") in (a, b):
                d += 1
                continue
            if "/" + name + '"' in r or "/" + name + ":" in r:
                j += 1
            keep.append(r)
        if j:
            return self.mig_inc(LSD, f"{name} is joined with other jars")
        if not d:
            return
        if ANCHOR not in keep:
            return self.mig_inc(LSD, "anchor line missing")
        if not any(LAUNCH in r for r in keep):
            return self.mig_inc(LSD, "launch line missing")
        if not self.mig_prep(LSD):
            return
        tmp = self.u(LSD) + ".oemu_tmp"
        shutil.copy2(self.u(LSD), tmp)
        with open(tmp, "wb") as f:
            f.write(("\n".join(keep) + "\n").encode("latin-1"))
        os.replace(tmp, self.u(LSD))
        self.log(f"migrate: lsd.sh without {name} ({d} lines)")

    def mig_stock(self, p, src, size):
        """Stock file back (PLAN_OPS.md 9). Skipped when done before (migrated.txt), and when the unit file has the
        stock size and this run found no trace of the old mod (clean car: no 53 MB copies). One copy, mode kept."""
        if not os.path.isfile(self.u(p)):
            return
        mt = os.path.join(self.st, "migrated.txt")
        if os.path.isfile(mt):
            with open(mt, newline="") as f:
                if p in f.read().split(NL):
                    return
        if self.size(self.u(p)) == int(size) and not self.mig_seen:
            with open(mt, "a", newline=NL) as f:
                f.write(p + NL)
            self.log(f"migrate: {p} has the stock size and no old mod was found: left as it is")
            return
        if not self.mig_prep(p):
            return
        tmp = self.u(p) + ".oemu_tmp"
        self.rm(tmp)
        shutil.copyfile(os.path.join(self.od, *src.split("/")), tmp)
        shutil.copymode(self.u(p), tmp)
        if self.size(tmp) != int(size):
            self.rm(tmp)
            return self.mig_inc(p, "short copy")
        os.replace(tmp, self.u(p))
        with open(mt, "a", newline=NL) as f:
            f.write(p + NL)
        self.log(f"migrate: stock {p}")

    def run_mig(self):
        fn = {"MIGRESTORE": self.mig_restore, "MIGLSD": self.mig_lsd, "MIGDEL": self.mig_del,
              "MIGGLOB": self.mig_glob, "MIGRMDIR": self.mig_rmdir, "MIGSTOCK": self.mig_stock}
        for l in self.ops:
            if l[0] in fn:
                fn[l[0]](*l[1:])

    def reconcile(self):
        entries = self.read_idx()
        if not entries and not os.path.isfile(self.idx):
            return
        dropped, dropf = set(), []
        for k, p, s in entries:
            if k != "DIR" and p not in self.targets:
                self.restore_entry(k, p, s)
                dropped.add(p)
                if k == "FILE":
                    dropf.append(p)
        for k, p, s in reversed(entries):
            if k == "DIR":
                if not os.path.isdir(self.u(p)):
                    dropped.add(p)
                else:
                    try:
                        os.rmdir(self.u(p))
                        self.log(f"removed folder {p}")
                        dropped.add(p)
                    except OSError:
                        pass
        with open(self.idx + ".oemu_tmp", "w", newline="\n") as f:
            for k, p, s in entries:
                if p not in dropped:
                    f.write(f"{k}\t{p}\t{s}\n")
        os.replace(self.idx + ".oemu_tmp", self.idx)
        for p in dropf:
            self.rm(self.b(p))
            d = os.path.dirname(self.b(p))
            while os.path.normcase(d) != os.path.normcase(self.bk):
                try:
                    os.rmdir(d)
                except OSError:
                    break
                d = os.path.dirname(d)

    def card_copy(self, p, s):
        cc = self.c(p)
        if self.size(cc) == s:
            return
        try:
            os.makedirs(os.path.dirname(cc), exist_ok=True)
            self.copy_checked(self.b(p), cc, s)
        except (Fail, OSError) as e:
            raise Fail(f"card copy failed: {e}")

    def backup_targets(self):
        for n, p in enumerate(self.targets, 1):
            self.fault(f"B{n}")
            k, s = self.idx_get(p)
            if k is None:
                if os.path.isfile(self.u(p)):
                    sz = self.size(self.u(p))
                    os.makedirs(os.path.dirname(self.b(p)), exist_ok=True)
                    self.copy_checked(self.u(p), self.b(p), sz)
                    try:
                        self.card_copy(p, sz)
                        self.idx_add("FILE", p, sz)
                    except (Fail, OSError):
                        self.drop_backup(p)
                        raise
                    self.log(f"backed up {p} ({sz} bytes)")
                else:
                    if os.path.isdir(self.u(p)):
                        raise Fail(f"target is a folder: {p}")
                    self.idx_add("ABSENT", p, 0)
                    self.log(f"new file {p}")
            else:
                if k == "FILE":
                    self.card_copy(p, int(s))
                if self.addon:
                    self.save_prev(p)

    def save_prev(self, p):
        """Add-on run, target already in backup.idx: keep the unit's current file (PREV) or note it is absent."""
        if os.path.isdir(self.u(p)):
            raise Fail(f"target is a folder: {p}")
        sz = self.size(self.u(p))
        if sz is not None:
            os.makedirs(os.path.dirname(self.a(p)), exist_ok=True)
            self.copy_checked(self.u(p), self.a(p), sz)
            line = f"PREV\t{p}\t{sz}\n"
            self.log(f"kept the current {p} ({sz} bytes) for an add-on undo")
        else:
            line = f"PREVABSENT\t{p}\t0\n"
        with open(self.pidx, "a", newline="\n") as f:
            f.write(line)

    def do_lsd(self):
        k, s = self.idx_get(LSD)
        if k != "FILE":
            raise Fail("lsd.sh not on the unit")
        with open(self.b(LSD), "rb") as f:
            data = f.read().decode("latin-1")
        recs = data.split("\n")
        if data.endswith("\n"):
            recs.pop()
        if recs.count(ANCHOR) != 1:
            raise Fail("lsd.sh: anchor line not found exactly once")
        have = set(recs)
        add = []
        for e in self.lsd_ents:
            line = 'BOOTCLASSPATH="$BOOTCLASSPATH:' + e + '"'
            if line not in have:
                add.append(line)
                have.add(line)
        out = []
        for r in recs:
            if r == ANCHOR:
                out.extend(add)
            out.append(r)
        if not (out.count(ANCHOR) == 1 and any(LAUNCH in r for r in out) and len(out) == len(recs) + len(add)):
            raise Fail("lsd.sh check failed")
        tmp = self.u(LSD) + ".oemu_tmp"
        shutil.copy2(self.b(LSD), tmp)
        with open(tmp, "wb") as f:
            f.write(("\n".join(out) + "\n").encode("latin-1"))
        os.replace(tmp, self.u(LSD))
        self.log(f"lsd.sh: class path entries {' '.join(self.lsd_ents)} ({len(add)} added)")

    def apply_ops(self):
        lsd_done = False
        for n, l in enumerate(self.ops, 1):
            self.fault(str(n))
            if l[0] == "PUT":
                src, dst, mode, size = l[1:]
                mk = []
                d = dst.rsplit("/", 1)[0]
                while not os.path.isdir(self.u(d)):
                    if not d:
                        raise Fail(f"no parent for {dst}")
                    mk.insert(0, d)
                    d = d.rsplit("/", 1)[0]
                for d in mk:
                    self.idx_add("DIR", d, 0)
                    os.mkdir(self.u(d))
                tmp = self.u(dst) + ".oemu_tmp"
                self.rm(tmp)
                srcp = os.path.join(self.od, *src.split("/"))
                try:
                    shutil.copyfile(srcp, tmp)
                except OSError:
                    self.rm(tmp)
                    raise Fail(f"copy failed: {src}")
                if self.size(tmp) != int(size):
                    self.rm(tmp)
                    raise Fail(f"short copy: {dst}")
                os.replace(tmp, self.u(dst))
                self.log(f"PUT {dst}")
            elif l[0] == "DEL":
                p = self.u(l[1])
                if os.path.isdir(p):
                    raise Fail(f"DEL target is a folder: {l[1]}")
                if os.path.isfile(p):
                    os.remove(p)
                    self.log(f"DEL {l[1]}")
                else:
                    self.log(f"DEL {l[1]} (not there)")
            elif l[0] == "LSDJAR" and not lsd_done:
                self.do_lsd()
                lsd_done = True
            if self.fail_at == f"K{n}":
                self.log(f"test: stopped dead after op {n}")
                raise Stop()

    def commit(self):
        if self.addon:
            os.makedirs(self.addons, exist_ok=True)
            self.copy_checked(self.plan, os.path.join(self.addons, self.addon + ".txt"), self.size(self.plan))
            if os.path.isdir(self.ap):
                shutil.rmtree(self.ap, ignore_errors=True)
            self.rm(self.pidx)
        else:
            self.copy_checked(self.plan, self.inst, self.size(self.plan))
            if os.path.isdir(self.addons):
                shutil.rmtree(self.addons)
                self.log("add-on records removed (this full card now defines the unit)")
        self.rm(self.jr)

    # ---- boot copy of the startup animation (BOOTSPLASH, PLAN_OPS.md section 15; = install.sh bs_*)
    @staticmethod
    def same(a, b):
        if not (os.path.isfile(a) and os.path.isfile(b)) or os.path.getsize(a) != os.path.getsize(b):
            return False
        with open(a, "rb") as fa, open(b, "rb") as fb:
            return fa.read() == fb.read()

    def bs_record(self):
        if not os.path.isfile(self.bsi):
            return None
        with open(self.bsi, newline="") as f:
            w = f.read().split()
        return (w + ["", "", ""])[:3]

    def bs_free(self):
        v = os.environ.get("OEMU_PERSIST_FREE_K", "")
        if v:
            return int(v) if v.isdigit() else None
        try:
            return shutil.disk_usage(self.u("/mnt/persist")).free // 1024
        except OSError:
            return None

    def bs_drop(self):
        if os.path.isdir(self.bsd):
            shutil.rmtree(self.bsd)
        self.rm(self.bsi)

    def bs_put(self, src, size):
        """-> (0 written | 1 failed | 2 not enough space, why); the boot copy is unchanged unless 0."""
        need = size // 1024 + 256
        free = self.bs_free()
        if free is None:
            return 2, f"/mnt/persist free space unknown, needs {need} KB"
        if free < need:
            return 2, f"/mnt/persist has {free} KB free, needs {need} KB"
        if self.fail_at == "BS":
            return 1, "injected failure at BS"
        bp = self.u(BOOTP)
        tmp = bp + ".oemu_tmp"
        self.rm(tmp)
        rc, why = 0, ""
        try:
            shutil.copyfile(src, tmp)
        except OSError:
            rc, why = 1, "copy to /mnt/persist failed"
        if rc == 0 and self.size(tmp) != size:
            rc, why = 1, f"short copy on /mnt/persist ({self.size(tmp)} bytes, want {size})"
        if rc == 0 and not self.same(tmp, src):
            rc, why = 1, "the copy on /mnt/persist differs from its source"
        if rc == 0:
            os.replace(tmp, bp)
        self.rm(tmp)
        return rc, why

    def bs_show(self):
        sz = self.size(self.u(BOOTP))
        self.log(f"  {BOOTP} {sz if sz is not None else 'missing'}")

    def bs_check(self):
        """Before apply (folder files as they were): bs_do = write | already | skip, bs_match. Writes nothing."""
        self.bs_do, self.bs_match = None, "-"
        if not self.boot:
            return
        t, src, size = self.boot
        self.bs_do = "skip"
        bp = self.u(BOOTP)
        if not os.path.isfile(bp):
            self.bs_why = f"no boot copy {BOOTP} on this unit"
            return
        if self.same(bp, os.path.join(self.od, *src.split("/"))):
            self.bs_do = "already"
            return
        if os.path.isfile(self.bsi):
            if any(self.same(bp, os.path.join(self.bsd, n)) for n in ("orig.canim", "wrote.canim", "next.canim")):
                self.bs_do = "write"
                self.log("boot copy: is the original or an earlier OEMUnlocker animation: it will be replaced")
                return
        cands = []
        for d in (self.u(SPLASH_DIR), self.b(SPLASH_DIR)):
            if os.path.isdir(d):
                cands += [os.path.join(d, n) for n in sorted(os.listdir(d)) if n.endswith(".canim")]
        for c in cands:
            if self.same(bp, c):
                self.bs_do, self.bs_match = "write", SPLASH_DIR + "/" + os.path.basename(c)
                self.log(f"boot copy: is the unit's {self.bs_match}: it will be replaced")
                return
        self.bs_why = "it is not a startup animation of this unit (a third-party or toolbox startup screen?)"

    def bs_write(self):
        t, src, size = self.boot
        bp = self.u(BOOTP)
        new = False
        if not os.path.isfile(self.bsi):
            s = self.size(bp)
            try:
                os.makedirs(self.bsd, exist_ok=True)
                self.copy_checked(bp, os.path.join(self.bsd, "orig.canim"), s)
                cc = self.c(BOOTP)
                if not self.same(os.path.join(self.bsd, "orig.canim"), cc):
                    os.makedirs(os.path.dirname(cc), exist_ok=True)
                    self.copy_checked(os.path.join(self.bsd, "orig.canim"), cc, s)
                with open(self.bsi + ".oemu_tmp", "w", newline="\n") as f:
                    f.write(f"BOOT\t{s}\t{self.bs_match}\n")
                os.replace(self.bsi + ".oemu_tmp", self.bsi)
            except (Fail, OSError) as e:
                self.log(f"boot copy: FAILED (original not kept: {e}): {BOOTP} not changed")
                self.rm(self.bsi + ".oemu_tmp")
                self.bs_drop()
                return
            new = True
            self.log(f"boot copy: original kept ({s} bytes, = {self.bs_match}) in /mnt/app/oemunlocker/bootsplash "
                     f"and on the card (oemunlocker/backup{BOOTP})")
        nxt = os.path.join(self.bsd, "next.canim")
        try:
            self.copy_checked(self.u(t), nxt, size)
        except (Fail, OSError) as e:
            self.log(f"boot copy: FAILED ({e}): {BOOTP} not changed")
            if new:
                self.bs_drop()
            return
        rc, why = self.bs_put(self.u(t), size)
        if rc == 0:
            os.replace(nxt, os.path.join(self.bsd, "wrote.canim"))
            self.log(f"boot copy: WRITTEN {t} -> {BOOTP} ({size} bytes): the car plays it from the next MMI start")
            return
        self.rm(nxt)
        if new:
            self.bs_drop()
        what = "SKIPPED, not enough space" if rc == 2 else "FAILED"
        self.log(f"boot copy: {what} ({why}): {BOOTP} not changed; {t} is installed but the car shows it only "
                 "after a startup-screen coding change")

    def bs_restore(self):
        """Original boot copy back. None = done / nothing to do (state dropped), else the error (state kept)."""
        rec = self.bs_record()
        if not rec:
            return None
        _, s, m = rec
        src = None
        for f in (os.path.join(self.bsd, "orig.canim"), self.c(BOOTP)):
            if src is None and str(self.size(f)) == s:
                src = f
        if src is None and m.startswith(SPLASH_DIR + "/") and m.endswith(".canim") and str(self.size(self.u(m))) == s:
            src = self.u(m)
            self.log(f"boot copy: original backup missing, using the stock {m} it matched")
        bp = self.u(BOOTP)
        if os.path.isfile(bp):
            if src and self.same(bp, src):
                self.log(f"boot copy: already the original ({BOOTP})")
                self.bs_drop()
                return None
            if not any(self.same(bp, os.path.join(self.bsd, n)) for n in ("wrote.canim", "next.canim")):
                self.log("boot copy: changed by something else since OEMUnlocker wrote it: left as it is")
                self.bs_drop()
                return None
        if not src:
            return "boot copy: no original to put back (backup missing)"
        rc, why = self.bs_put(src, int(s))
        if rc == 0:
            self.log(f"boot copy: original put back ({BOOTP}, {s} bytes)")
            self.bs_drop()
            self.bs_show()
            return None
        return f"boot copy: original not put back ({why})"

    def bs_after(self):
        """After the commit of an install; never fails it."""
        if not self.boot:
            if not self.addon and os.path.isfile(self.bsi):
                self.log("boot copy: this card has no startup animation: the original boot copy goes back")
                err = self.bs_restore()
                if err:
                    self.log(f"boot copy: FAILED: {err} (kept for the next run / uninstall)")
            return
        t, src, size = self.boot
        if self.bs_do == "already":
            self.log(f"boot copy: already this animation ({BOOTP} = {t})")
            if os.path.isfile(self.bsi):
                w = os.path.join(self.bsd, "wrote.canim")
                if not self.same(self.u(t), w):
                    try:
                        self.copy_checked(self.u(t), w, size)
                    except (Fail, OSError):
                        self.log("boot copy: warning: cannot keep wrote.canim")
                self.rm(os.path.join(self.bsd, "next.canim"))
        elif self.bs_do == "skip":
            self.log(f"boot copy: SKIPPED, {self.bs_why}: {BOOTP} left as it is; {t} is installed but the car shows "
                     "it only after a startup-screen coding change")
        elif self.bs_do == "write":
            self.bs_write()
        self.bs_show()

    def bs_status(self, t):
        if self.same(self.u(BOOTP), self.u(t)):
            self.log(f"MATCH {BOOTP} (= {t})")
        else:
            self.log(f"DIFF  {BOOTP} (is '{self.size(self.u(BOOTP))}' bytes, not {t}: the car plays another start "
                     "screen)")

    # ---- modes
    def finish(self, marker, code):
        self.log(marker)
        return code

    def rollback(self, err):
        self.log(f"FAILED: {err}")
        if self.addon:
            if self.addon_undo(self.idx_n):
                self.log("ROLLED BACK (add-on only; the earlier install is kept)")
                return self.finish("OEMU_INSTALL_FAILED", 2)
            self.log("UNDO INCOMPLETE: the journal stays, the next run tries again")
            return self.finish("OEMU_INSTALL_FAILED", 3)
        if self.undo_all():
            self.log("ROLLED BACK")
            return self.finish("OEMU_INSTALL_FAILED", 2)
        self.log("UNDO INCOMPLETE: the journal stays, the next run tries again")
        return self.finish("OEMU_INSTALL_FAILED", 3)

    def install(self):
        try:
            self.preflight()
        except (Fail, OSError) as e:
            self.log(f"REFUSED: {e}")
            return self.finish("OEMU_INSTALL_REFUSED", 1)
        if os.path.isfile(self.jr):
            if not self.undo_journal():
                self.log("undo of the interrupted run is incomplete")
                return self.finish("OEMU_INSTALL_FAILED", 3)
            self.log("interrupted run undone")
        self.idx_n = 0
        if self.addon:
            self.idx_n = len(self.read_idx())
            self.log(f"add-on card '{self.addon}': installs only its own changes, keeps what is installed "
                     f"({self.idx_n} backup.idx lines)")
        try:
            os.makedirs(self.bk, exist_ok=True)
            if self.addon:
                if os.path.isdir(self.ap):
                    shutil.rmtree(self.ap)
                self.rm(self.pidx)
            with open(self.jr, "w", newline="\n") as f:
                f.write(f"addon\t{self.idx_n}\n" if self.addon else "install\n")
            if not os.path.isfile(self.idx):
                open(self.idx, "w").close()
            if not self.addon:
                self.run_mig()
                self.reconcile()
            self.backup_targets()
            self.bs_check()
            self.apply_ops()
            self.commit()
        except Stop:
            return 9
        except (Fail, OSError) as e:
            return self.rollback(e)
        if self.addon:
            self.log(f"add-on '{self.addon}' installed; the other installed changes were kept")
        self.bs_after()
        if self.mig_incomplete:
            return self.finish("OEMU_INSTALL_OK_MIGRATE_INCOMPLETE", 0)
        return self.finish("OEMU_INSTALL_OK", 0)

    def remove_runtime_state(self):
        """The runtime's own state (DS1 prefs, presets): kept by install/reinstall/rollback, removed by uninstall."""
        if os.path.isdir(self.rt):
            shutil.rmtree(self.rt)
            self.log("removed runtime state " + RUNTIME_STATE)
        self.rmdir_rt_parent()

    def rmdir_rt_parent(self):
        par = os.path.dirname(self.rt)
        if os.path.isdir(par):
            try:
                os.rmdir(par)
                self.log("removed folder " + os.path.dirname(RUNTIME_STATE))
            except OSError:
                pass

    def uninstall(self):
        if not os.path.isdir(self.st):
            if not os.path.isdir(self.rt):
                self.log("not installed")
                return self.finish("OEMU_UNINSTALL_OK", 0)
            try:
                self.remove_runtime_state()
            except OSError as e:
                self.log(f"UNDO ERROR: {e}")
                return self.finish("OEMU_UNINSTALL_FAILED", 3)
            return self.finish("OEMU_UNINSTALL_OK", 0)
        with open(self.jr, "w", newline="\n") as f:
            f.write("uninstall\n")
        try:
            self.remove_runtime_state()
        except OSError as e:
            self.log(f"UNDO ERROR: {e}")
            self.log("UNDO INCOMPLETE: the journal stays, the next run tries again")
            return self.finish("OEMU_UNINSTALL_FAILED", 3)
        if self.undo_all():
            self.rmdir_rt_parent()
            return self.finish("OEMU_UNINSTALL_OK", 0)
        self.log("UNDO INCOMPLETE: the journal stays, the next run tries again")
        return self.finish("OEMU_UNINSTALL_FAILED", 3)

    def status_ops(self, rows):
        for r in rows:
            if r[0] == "PUT":
                sz = self.size(self.u(r[2]))
                self.log(f"{'MATCH' if str(sz) == r[4] else 'DIFF '} {r[2]} ({sz})")
            elif r[0] == "DEL":
                self.log(f"{'DIFF ' if os.path.isfile(self.u(r[1])) else 'MATCH'} {r[1]}")
            elif r[0] == "BOOTSPLASH":
                self.bs_status(r[1])

    def status(self):
        addons = sorted(n for n in os.listdir(self.addons) if n.endswith(".txt")
                        and os.path.isfile(os.path.join(self.addons, n))) if os.path.isdir(self.addons) else []
        if not os.path.isfile(self.inst):
            self.log("no full card installed (add-on cards only)" if addons else "not installed")
        else:
            with open(self.inst, newline="") as f:
                rows = [tuple(r.split("\t")) for r in f.read().split("\n") if r]
            self.log("installed.txt:")
            for r in rows:
                if r[0] in op.HEADER_KEYS or r[0] == "SUM":
                    self.log("  " + " ".join(r))
            for r in rows:
                if r[0] == "PUT":
                    sz = self.size(self.u(r[2]))
                    self.log(f"{'MATCH' if str(sz) == r[4] else 'DIFF '} {r[2]} ({sz})")
                elif r[0] == "DEL":
                    self.log(f"{'DIFF ' if os.path.isfile(self.u(r[1])) else 'MATCH'} {r[1]}")
                elif r[0] == "BOOTSPLASH":
                    self.bs_status(r[1])
                elif r[0] == "LSDJAR":
                    line = 'BOOTCLASSPATH="$BOOTCLASSPATH:' + r[1][len("/mnt/app"):] + '"'
                    try:
                        with open(self.u(LSD), encoding="latin-1", newline="") as f:
                            n = f.read().split("\n").count(line)
                    except OSError:
                        n = 0
                    self.log(f"{'MATCH' if n == 1 else 'DIFF '} lsd.sh has {r[1][len('/mnt/app'):]}")
        for n in addons:
            with open(os.path.join(self.addons, n), newline="") as f:
                rows = [tuple(r.split("\t")) for r in f.read().split("\n") if r]
            self.log(f"add-on {n[:-4]}:")
            for r in rows:
                if r[0] in ("BUILD", "SUM"):
                    self.log("  " + " ".join(r))
            self.status_ops(rows[5:])
        if os.path.isfile(self.jr):
            self.log("journal present: a run was interrupted (the next install or uninstall undoes it)")
        for e in self.read_idx():
            self.log("  " + " ".join(e))
        rec = self.bs_record()
        if rec:
            self.log(f"boot copy: OEMUnlocker wrote {BOOTP}; original kept ({rec[1]} bytes, was {rec[2]})")
        return self.finish("OEMU_STATUS_OK", 0)


def pick_auto(card):
    """auto: switch auto-run off, then the mode from trigger files in <card>/oemunlocker/."""
    sw = os.path.join(card, "Swdlautorun.txt")
    if os.path.isfile(sw):
        os.replace(sw, os.path.join(card, "_Swdlautorun.txt"))
    od = os.path.join(card, "oemunlocker")
    names = os.listdir(od) if os.path.isdir(od) else []
    names = [n for n in names if not n.lower().endswith(".sh")]
    if any(n.lower().startswith("uninstall") for n in names):
        return "uninstall"
    if any(n.lower().startswith("status") for n in names):
        return "status"
    return "install"


def run(mode, root, card, train=None, fail_at=None):
    """Returns (exit code, log lines)."""
    if mode == "auto":
        mode = pick_auto(card)
    if mode not in ("install", "uninstall", "status"):
        raise ValueError(mode)
    r = Run(root, card, train, fail_at)
    r.open_log(mode)
    code = getattr(r, mode)()
    return code, r.lines


def install(root, card, train=None, fail_at=None):
    return run("install", root, card, train, fail_at)[0]


def uninstall(root, card):
    return run("uninstall", root, card)[0]


def status(root, card):
    return run("status", root, card)[0]


def main(argv=None):
    ap = argparse.ArgumentParser(description="OEMUnlocker virtual installer (card/1)")
    ap.add_argument("mode", choices=["install", "uninstall", "status", "auto"])
    ap.add_argument("--root", required=True)
    ap.add_argument("--card", required=True)
    ap.add_argument("--train")
    a = ap.parse_args(argv)
    code, lines = run(a.mode, a.root, a.card, a.train)
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    sys.exit(main())
