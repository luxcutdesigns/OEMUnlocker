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


class Fail(Exception):
    pass


class Stop(Exception):
    """OEMU_FAIL_AT=K<n>: simulated power loss."""


def make_virtual_unit(fw_app_root, dest_root, files=None, train=None):
    """Fresh virtual unit at dest_root from a firmware profile's /mnt/app (FwProfile.app_root, or a folder that
    holds mnt/app). files = unit paths to copy (default: all). Writes version.txt when train is known (argument,
    or the profile.json next to the profile's unit/ folder)."""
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
    if train:
        vd = os.path.join(dest_root, "net", "rcc", "dev", "shmem")
        os.makedirs(vd)
        with open(os.path.join(vd, "version.txt"), "w", newline="\n") as f:
            f.write(f"Current train = '{train}'\n")
    return dest_root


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
        self.rt = self.u(RUNTIME_STATE)
        self.lines = []
        self.log_path = None
        self.dbg = None
        self.mig_incomplete = False
        self.archived = set()

    # ---- paths and logs
    def u(self, p):
        return os.path.join(self.root, *p.lstrip("/").split("/"))

    def b(self, p):
        return os.path.join(self.bk, *p.lstrip("/").split("/"))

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
        self.lsd_ents = [l[1][len("/mnt/app"):] for l in ops if l[0] == "LSDJAR"]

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
        need_k += maxput // 1024 + 1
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
        if not os.path.isfile(self.u(p)):
            return
        mt = os.path.join(self.st, "migrated.txt")
        if os.path.isfile(mt):
            with open(mt, newline="") as f:
                if p in f.read().split("\n"):
                    return
        if not self.mig_prep(p):
            return
        tmp = self.u(p) + ".oemu_tmp"
        self.rm(tmp)
        shutil.copy2(self.u(p), tmp)
        shutil.copyfile(os.path.join(self.od, *src.split("/")), tmp)
        if self.size(tmp) != int(size):
            self.rm(tmp)
            return self.mig_inc(p, "short copy")
        os.replace(tmp, self.u(p))
        with open(mt, "a", newline="\n") as f:
            f.write(p + "\n")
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
                    self.card_copy(p, sz)
                    self.idx_add("FILE", p, sz)
                    self.log(f"backed up {p} ({sz} bytes)")
                else:
                    if os.path.isdir(self.u(p)):
                        raise Fail(f"target is a folder: {p}")
                    self.idx_add("ABSENT", p, 0)
                    self.log(f"new file {p}")
            elif k == "FILE":
                self.card_copy(p, int(s))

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
        self.copy_checked(self.plan, self.inst, self.size(self.plan))
        self.rm(self.jr)

    # ---- modes
    def finish(self, marker, code):
        self.log(marker)
        return code

    def rollback(self, err):
        self.log(f"FAILED: {err}")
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
            if not self.undo_all():
                self.log("undo of the interrupted run is incomplete")
                return self.finish("OEMU_INSTALL_FAILED", 3)
            self.log("interrupted run undone")
        try:
            os.makedirs(self.bk, exist_ok=True)
            with open(self.jr, "w", newline="\n") as f:
                f.write("install\n")
            if not os.path.isfile(self.idx):
                open(self.idx, "w").close()
            self.run_mig()
            self.reconcile()
            self.backup_targets()
            self.apply_ops()
            self.commit()
        except Stop:
            return 9
        except (Fail, OSError) as e:
            return self.rollback(e)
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

    def status(self):
        if not os.path.isfile(self.inst):
            self.log("not installed")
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
                elif r[0] == "LSDJAR":
                    line = 'BOOTCLASSPATH="$BOOTCLASSPATH:' + r[1][len("/mnt/app"):] + '"'
                    try:
                        with open(self.u(LSD), encoding="latin-1", newline="") as f:
                            n = f.read().split("\n").count(line)
                    except OSError:
                        n = 0
                    self.log(f"{'MATCH' if n == 1 else 'DIFF '} lsd.sh has {r[1][len('/mnt/app'):]}")
        if os.path.isfile(self.jr):
            self.log("journal present: a run was interrupted (the next install or uninstall undoes it)")
        for e in self.read_idx():
            self.log("  " + " ".join(e))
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
