#!/usr/bin/env python3
"""OneKey test suite: runs the addon in a real Lua 5.1 (lupa) against the fake
client in tests/wowstub.lua.

    python3 tests/run_tests.py            # all tests
    python3 tests/run_tests.py -k macro   # only tests whose name contains "macro"
    python3 tests/run_tests.py --json out.json

Exit code 0 when every test passes. Needs: pip install lupa
"""
import argparse, json, os, re, sys, time, traceback

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADDON = os.path.join(ROOT, "OneKeyDruid")
STUB = os.path.join(ROOT, "tests", "wowstub.lua")
MACRO_LIMIT = 255

try:
    from lupa.lua51 import LuaRuntime
except ImportError:  # lupa without a bundled 5.1
    sys.exit("lupa with Lua 5.1 is needed: pip install lupa")


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def toc_files():
    toc = read(os.path.join(ADDON, "OneKeyDruid.toc"))
    return [l.strip() for l in toc.splitlines() if l.strip().endswith(".lua")]


def toc_field(name):
    m = re.search(r"^## %s:\s*(.+)$" % re.escape(name), read(os.path.join(ADDON, "OneKeyDruid.toc")), re.M)
    return m.group(1).strip() if m else None


# Spells by class with the level they are learned at (Classic levels; the test
# only needs a believable set per level). id -> (name, level)
DRUID_SPELLS = {
    5176: ("Wrath", 1), 1126: ("Mark of the Wild", 1), 5185: ("Healing Touch", 1),
    8921: ("Moonfire", 4), 774: ("Rejuvenation", 4), 467: ("Thorns", 6), 339: ("Entangling Roots", 8),
    5487: ("Bear Form", 10), 6807: ("Maul", 10), 99: ("Demoralizing Roar", 10), 6795: ("Growl", 10),
    8936: ("Regrowth", 12), 5229: ("Enrage", 12), 5211: ("Bash", 14), 1066: ("Aquatic Form", 16),
    770: ("Faerie Fire", 18), 2637: ("Hibernate", 18), 16689: ("Nature's Grasp", 10),
    768: ("Cat Form", 20), 1082: ("Claw", 20), 1079: ("Rip", 20), 5215: ("Prowl", 20),
    5221: ("Shred", 20), 1822: ("Rake", 24), 5217: ("Tiger's Fury", 24), 783: ("Travel Form", 30),
    22568: ("Ferocious Bite", 24), 6785: ("Ravage", 32), 9005: ("Pounce", 36), 22842: ("Frenzied Regeneration", 36), 20580: ("Shadowmeld", 1),
    2383: ("Find Herbs", 1), 1850: ("Dash", 26), 779: ("Swipe", 16),
}


class Suite:
    def __init__(self, only=None):
        self.only = only
        self.results = []

    def test(self, name):
        def wrap(fn):
            if self.only and self.only not in name:
                return fn
            t0 = time.time()
            try:
                problems = fn() or []
            except Exception:
                problems = ["exception: " + traceback.format_exc(limit=3)]
            self.results.append({"name": name, "ok": not problems, "problems": problems[:20],
                                 "more": max(0, len(problems) - 20), "secs": round(time.time() - t0, 2)})
            return fn
        return wrap


COVERAGE = os.environ.get("OKD_COVERAGE") == "1"
_HIT = {}  # file -> set of executed lines


def new_lua():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(read(STUB))
    if COVERAGE:
        # Lua line hook: records every executed line of the addon's chunks
        lua.execute("""COV = {}
        debug.sethook(function(_, line)
            local s = debug.getinfo(2, "S").source
            if s:sub(1, 1) == "@" then
                local t = COV[s] if not t then t = {} COV[s] = t end
                t[line] = true
            end
        end, "l")""")
        _COV_RUNTIMES.append(lua)
    return lua


_COV_RUNTIMES = []


def collect_coverage():
    for lua in _COV_RUNTIMES:
        cov = lua.eval("COV")
        for src in cov.keys():
            name = str(src)[1:]
            hits = _HIT.setdefault(name, set())
            for ln in cov[src].keys():
                hits.add(int(ln))
    _COV_RUNTIMES.clear()


_NONEXEC = re.compile(r"^\s*(--.*|end[,);]*|else|\}[,)]*|\)|\]\]|)\s*$")


def coverage_report(minimum=None):
    """Approximate line coverage: a line counts as executable unless it is
    blank, a comment, or a bare closer. Data files are excluded."""
    collect_coverage()
    rows, tot_e, tot_h = [], 0, 0
    for f in toc_files():
        if not f.endswith(".lua") or f == "QuestData.lua":
            continue
        lines = read(os.path.join(ADDON, f)).split("\n")
        in_long = False
        exe = set()
        for i, l in enumerate(lines, 1):
            if in_long:
                if "]]" in l:
                    in_long = False
                continue
            if l.strip().startswith("--[["):
                in_long = "]]" not in l
                continue
            if not _NONEXEC.match(l):
                exe.add(i)
        hit = _HIT.get(f, set()) & exe
        rows.append((f, len(hit), len(exe)))
        tot_e += len(exe)
        tot_h += len(hit)
    print("\nLine coverage (approximate)")
    for f, h, e in rows:
        print("  %-14s %5d/%-5d %5.1f%%" % (f, h, e, 100.0 * h / max(e, 1)))
    pct = 100.0 * tot_h / max(tot_e, 1)
    print("  %-14s %5d/%-5d %5.1f%%" % ("total", tot_h, tot_e, pct))
    if minimum is not None and pct < minimum:
        print("coverage %.1f%% is below the gate %.1f%%" % (pct, minimum))
        return False
    return True


def load_addon(lua, files=None):
    """Load the toc's files in order, as the client does. Returns load errors."""
    ns = lua.eval("{}")
    loader = lua.eval("""function(src, name, ns)
        local f, e = loadstring(src, "@" .. name)
        if not f then return "compile " .. name .. ": " .. tostring(e) end
        local ok, err = pcall(f, "OneKeyDruid", ns)
        if not ok then return "run " .. name .. ": " .. tostring(err) end
    end""")
    errs = []
    for f in files or toc_files():
        e = loader(read(os.path.join(ADDON, f)), f, ns)
        if e:
            errs.append(e)
    return ns, errs


def set_class(lua, cls, class_id, level, spells):
    """spells: id -> name of everything learned."""
    lua.execute("STUB.known = {} STUB.names = {}")
    known, names = lua.eval("STUB.known"), lua.eval("STUB.names")
    for sid, name in spells.items():
        known[sid] = name
        names[sid] = name
    lua.execute('STUB.class = "%s" STUB.classId = %d STUB.level = %d' % (cls, class_id, level))


def druid_fight(lua, ns, level, mode, selfcast=True):
    return druid_macros(lua, ns, level, mode, selfcast).fight


def druid_macros(lua, ns, level, mode, selfcast=True, mana=None, extra="", forms="{B=1,A=2,C=3}", drop=()):
    """The druid macros at a level, with every spell and talent known
    (Feral Charge included), as Logic.BuildMacros makes them."""
    N = lua.eval("""{bear="Bear Form",cat="Cat Form",ht="Healing Touch",rejuv="Rejuvenation",regrowth="Regrowth",
     grasp="Nature's Grasp",bash="Bash",maul="Maul",wrath="Wrath",moonfire="Moonfire",roots="Entangling Roots",
     enrage="Enrage",roar="Demoralizing Roar",claw="Claw",rip="Rip",rake="Rake",shred="Shred",prowl="Prowl",
     ff="Faerie Fire (Feral)",fb="Ferocious Bite",ravage="Ravage",pounce="Pounce",tf="Tiger's Fury",
     hibernate="Hibernate",thorns="Thorns",motw="Mark of the Wild",direbear="Dire Bear Form",
     charge="Feral Charge - Cat",chargeBear="Feral Charge",travel="Travel Form",shadowmeld="Shadowmeld",dash="Dash",swipe="Swipe"}""")
    kb = {v: k for k, v in N.items()}
    kb["Faerie Fire"] = "ff"
    kn = lua.eval("{}")
    for sid, (name, lvl) in DRUID_SPELLS.items():
        if lvl <= level and name in kb:
            kn[kb[name]] = True
    if level >= 20:
        kn["charge"] = True
        kn["chargeBear"] = True
    for k in drop:
        kn[k] = None
    cfg = lua.eval("{}")
    for k in ns.Logic.DEFAULTS.keys():
        cfg[k] = ns.Logic.DEFAULTS[k]
    cfg["enrage"] = True
    o = ns.Logic.BuildMacros(kn, N, lua.eval(forms), mode, cfg,
                             lua.eval("{selfcast=%s,potion=118,food=4536,water=159,mana=%s,%s}" % (
                                 "true" if selfcast else "false", mana or "nil", extra)))
    return o


def druid_spells(level):
    return {sid: n for sid, (n, lvl) in DRUID_SPELLS.items() if lvl <= level}


def lua_list(t):
    return [t[i] for i in range(1, len(t) + 1)] if t else []


def run_session(lua, with_target=True):
    """Login, rest, pull, fight, leave combat, slash commands. Returns errors."""
    errs = []
    errs += lua_list(lua.eval("STUB.fire")("ADDON_LOADED", "OneKeyDruid"))
    errs += lua_list(lua.eval("STUB.fire")("PLAYER_LOGIN"))
    errs += lua_list(lua.eval("STUB.fire")("PLAYER_ENTERING_WORLD"))
    errs += lua_list(lua.eval("STUB.tick")(20, 0.25))
    if with_target:
        lua.execute('STUB.targetName = "Redridge Mongrel" STUB.targetLevel = STUB.level')
        errs += lua_list(lua.eval("STUB.tick")(8, 0.25))
    # the client fires REGEN_DISABLED just before the lockdown starts
    errs += lua_list(lua.eval("STUB.fire")("PLAYER_REGEN_DISABLED"))
    lua.execute("STUB.combat = true")
    errs += lua_list(lua.eval("STUB.fire")("UNIT_COMBAT", "player", "WOUND", "", 10, 1))
    errs += lua_list(lua.eval("STUB.tick")(40, 0.25))
    lua.execute("STUB.combat = false STUB.targetName = nil")
    errs += lua_list(lua.eval("STUB.fire")("PLAYER_REGEN_ENABLED"))
    errs += lua_list(lua.eval("STUB.tick")(10, 0.25))
    for cmd in ["", "status", "quests", "where", "go", "skip", "skip clear", "herbs", "brave off",
                "alarm on", "lang fi", "runtest", "report", "session", "presses"]:
        e = lua.eval("STUB.slash")(cmd)
        if e:
            errs.append("/okd %s: %s" % (cmd, e))
    return errs


def macro_attrs(lua):
    out = {}
    attrs = lua.eval("STUB.attrs")
    for k in attrs.keys():
        if str(k).endswith(":macrotext") and attrs[k]:
            out[str(k)] = str(attrs[k])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-k", dest="only")
    ap.add_argument("--json")
    ap.add_argument("--min-coverage", type=float, help="with OKD_COVERAGE=1: fail below this %%")
    a = ap.parse_args()
    S = Suite(a.only)

    @S.test("compile: every Lua file compiles in Lua 5.1")
    def _():
        lua = LuaRuntime()
        check = lua.eval("function(s, n) local f, e = loadstring(s, n) return e end")
        bad = []
        for dirpath, _, files in os.walk(ROOT):
            if "/.git" in dirpath:
                continue
            for f in files:
                if f.endswith(".lua"):
                    p = os.path.join(dirpath, f)
                    e = check(read(p), f)
                    if e:
                        bad.append("%s: %s" % (os.path.relpath(p, ROOT), e))
        return bad

    @S.test("toc: files exist, versions agree, interface set")
    def _():
        p = []
        for f in toc_files():
            if not os.path.exists(os.path.join(ADDON, f)):
                p.append("toc lists a missing file: " + f)
        v = toc_field("Version")
        if not v:
            p.append("no ## Version")
        for f in ("Core.lua", "OneKey.lua"):
            m = re.search(r'local VERSION = "([^"]+)"', read(os.path.join(ADDON, f)))
            if not m or m.group(1) != v:
                p.append("%s VERSION %s != toc %s" % (f, m and m.group(1), v))
        if toc_field("Interface") is None:
            p.append("no ## Interface")
        if toc_field("SavedVariablesPerCharacter") != "OneKeyDruidDB":
            p.append("SavedVariables renamed: players would lose their settings")
        return p

    @S.test("macro: druid macros fit 255 characters at every level and setting")
    def _():
        p = []
        lua = new_lua()
        ns, errs = load_addon(lua, ["Logic.lua"])
        if errs:
            return errs
        L = ns.Logic
        N = lua.eval("""{bear="Bear Form",cat="Cat Form",ht="Healing Touch",rejuv="Rejuvenation",regrowth="Regrowth",
            grasp="Nature's Grasp",bash="Bash",maul="Maul",wrath="Wrath",moonfire="Moonfire",roots="Entangling Roots",
            enrage="Enrage",roar="Demoralizing Roar",claw="Claw",rip="Rip",rake="Rake",shred="Shred",prowl="Prowl",
            ff="Faerie Fire (Feral)",fb="Ferocious Bite",ravage="Ravage",pounce="Pounce",tf="Tiger's Fury",hibernate="Hibernate",
            thorns="Thorns",motw="Mark of the Wild",direbear="Dire Bear Form",shadowmeld="Shadowmeld",
            travel="Travel Form",aquatic="Aquatic Form"}""")
        key_by_name = {v: k for k, v in N.items()}
        key_by_name["Faerie Fire"] = "ff"  # the client resolves ff to the feral spell
        for level in (1, 4, 10, 14, 18, 20, 22, 24, 30, 32, 36, 40):
            kn = lua.eval("{}")
            for sid, (name, lvl) in DRUID_SPELLS.items():
                if lvl <= level and name in key_by_name:
                    kn[key_by_name[name]] = True
            forms = lua.eval("{B=1,A=2,C=3}") if level >= 20 else lua.eval("{B=1}") if level >= 10 else lua.eval("{}")
            for mode in ("caster", "bear", "cat"):
                if mode == "cat" and level < 20 or mode == "bear" and level < 10:
                    continue
                for sc in ("true", "false"):
                    items = lua.eval("{selfcast=%s,potion=118,food=4536,water=159}" % sc)
                    o = L.BuildMacros(kn, N, forms, mode, L.DEFAULTS, items)
                    for k in o.keys():
                        v = o[k]
                        if isinstance(v, str) and len(v) > MACRO_LIMIT:
                            p.append("level %d %s %s: %d chars" % (level, mode, k, len(v)))
                    fight = o.fight or ""
                    if mode == "cat" and "Claw" not in fight:
                        p.append("level %d cat fight has no Claw" % level)
                    if mode == "cat" and level >= 18 and "Faerie Fire" not in fight:
                        p.append("level %d cat fight lost Faerie Fire (selfcast %s)" % (level, sc))
                    if mode != "caster" and "Wrath" in N.values() and level >= 1 and "wrath" in kn.keys() \
                            and "nocombat" not in fight:
                        p.append("level %d %s fight has no out-of-combat pull (selfcast %s)" % (level, mode, sc))
                    if mode == "bear" and level >= 18 and "Faerie Fire" not in fight:
                        p.append("level %d bear fight lost Faerie Fire (selfcast %s)" % (level, sc))
                    for k in o.keys():
                        v = o[k]
                        if isinstance(v, str) and re.search(r"\(Feral\)(?!\()", v):
                            p.append("level %d %s %s: 'Faerie Fire (Feral)' without () is read as a rank" % (level, mode, k))
                    if mode == "bear" and "Maul" not in fight:
                        p.append("level %d bear fight has no Maul" % level)
                    if mode != "caster" and "Form" not in fight:
                        p.append("level %d %s fight never shifts into a form" % (level, mode))
                    cp = o.catpull or ""
                    if mode == "cat" and "Prowl" in cp and "Claw" not in cp and "Pounce" not in cp:
                        p.append("level %d catpull without an opener" % level)
                    for pos in ("Ravage", "Shred"):
                        if pos in cp:
                            p.append("level %d catpull has %s, which fails from the front and stops F" % (level, pos))
        return p

    @S.test("macro: nuke mode ends in a form")
    def _():
        lua = new_lua()
        ns, errs = load_addon(lua, ["Logic.lua"])
        N = lua.eval('{bear="Bear Form",cat="Cat Form",wrath="Wrath",moonfire="Moonfire",claw="Claw",rip="Rip",maul="Maul"}')
        kn = lua.eval("{bear=true,cat=true,wrath=true,moonfire=true,claw=true,rip=true,maul=true}")
        o = ns.Logic.BuildMacros(kn, N, lua.eval("{B=1,C=3}"), "cat", ns.Logic.DEFAULTS, lua.eval("{}"))
        if o.nuke and "Cat Form" not in o.nuke:
            return ["nuke macro never shifts into a form: a fight could stay in caster form"]

    @S.test("macro: a druid with no form opens with Wrath and casts Moonfire only once the mob has aggroed")
    def _():
        p = []
        lua = new_lua()
        ns, errs = load_addon(lua, ["Logic.lua"])
        N = lua.eval('{wrath="Wrath",moonfire="Moonfire"}')
        for kn_s, has_moon in (("{wrath=true,moonfire=true}", True), ("{wrath=true}", False)):
            o = ns.Logic.BuildMacros(lua.eval(kn_s), N, lua.eval("{}"), "nuke", ns.Logic.DEFAULTS, lua.eval("{}"))
            m = str(o.fight)
            if len(m) > 255:
                p.append("macro is %d characters" % len(m))
            if has_moon:
                if "[noform,nocombat,harm] Wrath" not in m:
                    p.append("no Wrath opener before the fight: %r" % m)
                if "[noform,combat]" not in m or m.index("Moonfire") < m.index("[noform,combat]"):
                    p.append("Moonfire is not limited to combat: %r" % m)
                seq = [l for l in m.split("\n") if "castsequence" in l]
                if not seq or seq[0].split("reset=target/combat")[1].split(",")[0].strip() != "Moonfire":
                    p.append("the in-combat sequence does not start with Moonfire: %r" % seq)
            elif "nocombat" in m:
                p.append("without Moonfire there should be no opener line: %r" % m)
        # Rejuvenation on yourself once the mob has come (owner, 6.12.2026)
        N2 = lua.eval('{wrath="Wrath",moonfire="Moonfire",rejuv="Rejuvenation"}')
        k2 = lua.eval("{wrath=true,moonfire=true,rejuv=true}")
        for sc in (False, True):
            items = lua.eval("{selfcast=%s}" % ("true" if sc else "false"))
            m = str(ns.Logic.BuildMacros(k2, N2, lua.eval("{}"), "nuke", ns.Logic.DEFAULTS, items).fight)
            if m.count("Rejuvenation") != 1 or len(m) > 255:
                p.append("selfcast %s: Rejuvenation is not in the low-level macro exactly once: %r" % (sc, m))
            elif sc and "reset=target/combat Rejuvenation, Moonfire" not in m:
                p.append("selfcast: the sequence does not start with Rejuvenation, Moonfire: %r" % m)
            elif not sc and ("[noform,combat,@player] reset=target/combat Rejuvenation" not in m or m.index("Rejuvenation") > m.index("Moonfire")):
                p.append("no selfcast: Rejuvenation on yourself is missing or after Moonfire: %r" % m)
            if "[noform,nocombat,harm] Wrath" not in m:
                p.append("the Wrath opener is gone: %r" % m)
        # mana proven low (an upper bound below the cost): no Rejuvenation, the damage spells stay
        low = lua.eval("{selfcast=true, mana={cost={rejuv=30, wrath=20}, est=25, ub=30}}")
        m = str(ns.Logic.BuildMacros(k2, N2, lua.eval("{}"), "nuke", ns.Logic.DEFAULTS, low).fight)
        if "Rejuvenation" in m or "Moonfire" not in m:
            p.append("Rejuvenation with too little mana, or the damage spells lost: %r" % m)
        enough = lua.eval("{selfcast=true, mana={cost={rejuv=30, wrath=20}, est=60, ub=90}}")
        if "Rejuvenation" not in str(ns.Logic.BuildMacros(k2, N2, lua.eval("{}"), "nuke", ns.Logic.DEFAULTS, enough).fight):
            p.append("enough mana, but no Rejuvenation")
        # pull off with the sequence in one: Rejuvenation must not go before the mob has come
        nopull = lua.eval("{}")
        for k, v in ns.Logic.DEFAULTS.items():
            nopull[k] = v
        nopull.pull = False
        if "Rejuvenation" in str(ns.Logic.BuildMacros(k2, N2, lua.eval("{}"), "nuke", nopull, lua.eval("{selfcast=true}")).fight):
            p.append("pull off with auto self cast: Rejuvenation could be cast before the fight")
        no_hot = lua.eval("{}")
        for k, v in ns.Logic.DEFAULTS.items():
            no_hot[k] = v
        no_hot.prehot = False
        if "Rejuvenation" in str(ns.Logic.BuildMacros(k2, N2, lua.eval("{}"), "nuke", no_hot, lua.eval("{}")).fight):
            p.append("prehot off: Rejuvenation is still on the key")
        # the pull setting off: no opener from range, the old sequence
        lua.execute("NOPULL = {}; for k, v in pairs(...) do NOPULL[k] = v end; NOPULL.pull = false", ns.Logic.DEFAULTS)
        o = ns.Logic.BuildMacros(lua.eval("{wrath=true,moonfire=true}"), N, lua.eval("{}"), "nuke", lua.eval("NOPULL"), lua.eval("{}"))
        if "nocombat" in str(o.fight):
            p.append("pull off: the Wrath opener is still there: %r" % str(o.fight))
        return p

    @S.test("keys: /okd bind takes only real keys and never the emergency key")
    def _():
        p = []
        lua = new_lua()
        ns, errs = load_addon(lua, ["Logic.lua"])
        KN = ns.Logic.KeyName

        def K(x):
            r = KN(x)
            return r if isinstance(r, tuple) else (r, None)
        for good, want in (("f", "F"), (" g ", "G"), ("F12", "F12"), ("numpad5", "NUMPAD5"), ("button4", "BUTTON4")):
            if K(good)[0] != want:
                p.append("%r should be the key %s" % (good, want))
        for bad in ("shift-f", "F G", "\u00e4", "50%", "F13", "", "ctrl-x"):
            if K(bad)[0] is not None:
                p.append("%r was accepted as a key" % bad)
        for cls, cid in (("DRUID", 11), ("MAGE", 8)):
            lua = new_lua()
            spells = druid_spells(20) if cls == "DRUID" else \
                {v[1]: v[2] for v in load_addon(new_lua(), ["Classes.lua"])[0].CLASSES[cls].spells.values()}
            set_class(lua, cls, cid, 20, spells)
            lua.execute("STUB.buffs = {}")
            ns, e2 = load_addon(lua)
            p += e2
            fire, slash = lua.eval("STUB.fire"), lua.eval("STUB.slash")
            for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
                p += lua_list(fire(e, "OneKeyDruid"))
            for cmd in ("bind F", "sos G", "bind G", "bind shift-f"):
                e = slash(cmd)
                if e:
                    p.append("%s /okd %s: %s" % (cls, cmd, e))
            b = lua.eval("STUB.bindings")
            if b["SHIFT-SHIFT-F"]:
                p.append("%s: bound SHIFT-SHIFT-F" % cls)
            if not b["F"]:
                p.append("%s: /okd bind G (the emergency key) moved the fight key off F" % cls)
        return p

    @S.test("keys: a new druid (no key saved) gets F at login; /okd unbind keeps it unbound")
    def _():
        p = []
        lua = new_lua()
        set_class(lua, "DRUID", 11, 5, druid_spells(5))
        lua.execute("STUB.buffs = {}")
        ns, e2 = load_addon(lua)
        p += e2
        fire, slash = lua.eval("STUB.fire"), lua.eval("STUB.slash")
        for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
            p += lua_list(fire(e, "OneKeyDruid"))
        b = lua.eval("STUB.bindings")
        if not b["F"]:
            p.append("a new druid: F is not bound after login")
        if not b["SHIFT-F"]:
            p.append("a new druid: Shift+F is not bound after login")
        if not any("bound to F" in str(x) for x in lua.eval("STUB.printed").values()):
            p.append("a new druid: no word that F is bound: %r" % list(lua.eval("STUB.printed").values())[:3])
        # the owner's own choice stays: unbound, then a new login
        e = slash("unbind")
        if e:
            p.append("/okd unbind: %s" % e)
        lua.execute("STUB.bindings = {}")
        for ev in ("PLAYER_LOGIN",):
            p += lua_list(fire(ev, "OneKeyDruid"))
        if lua.eval("STUB.bindings")["F"]:
            p.append("unbound by the owner: a new login bound F again")
        return p

    for cls, cid in (("DRUID", 11), ("MAGE", 8)):
        @S.test("reload in combat: %s keys work once the fight ends" % cls.lower())
        def _(cls=cls, cid=cid):
            lua = new_lua()
            spells = druid_spells(20) if cls == "DRUID" else \
                {v[1]: v[2] for v in load_addon(new_lua(), ["Classes.lua"])[0].CLASSES[cls].spells.values()}
            set_class(lua, cls, cid, 20, spells)
            lua.execute("STUB.buffs = {} STUB.combat = true")
            ns, errs = load_addon(lua)
            fire, tick = lua.eval("STUB.fire"), lua.eval("STUB.tick")
            for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
                errs += lua_list(fire(e, "OneKeyDruid"))
            errs += lua_list(tick(8, 0.25))
            for v in lua_list(lua.eval("STUB.violations")):
                errs.append("taint while locked: " + v)
            lua.execute("STUB.combat = false STUB.violations = {}")
            errs += lua_list(fire("PLAYER_REGEN_ENABLED"))
            errs += lua_list(tick(4, 0.25))
            attrs = lua.eval("STUB.attrs")
            types = [str(k) for k in attrs.keys() if str(k).endswith(":type") and attrs[k] == "macro"]
            if len(types) < 5:
                errs.append("only %d buttons got type=macro after the fight" % len(types))
            return errs

    @S.test("lang: English only, an old Finnish setting is dropped")
    def _():
        p = []
        for cls, cid in (("DRUID", 11), ("MAGE", 8)):
            lua = new_lua()
            spells = druid_spells(20) if cls == "DRUID" else \
                {v[1]: v[2] for v in load_addon(new_lua(), ["Classes.lua"])[0].CLASSES[cls].spells.values()}
            set_class(lua, cls, cid, 20, spells)
            lua.execute('STUB.buffs = {} OneKeyDruidDB = { lang = "fi", langSet = 29, version = 29 }')
            ns, errs = load_addon(lua)
            p += errs
            fire = lua.eval("STUB.fire")
            for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
                p += lua_list(fire(e, "OneKeyDruid"))
            lang = lua.eval("OneKeyDruidDB.lang")
            if lang is not None:
                p.append("%s: the old language setting is still there: %r" % (cls.lower(), lang))
            lua.eval("STUB.slash")("lang fi")
            if lua.eval("OneKeyDruidDB.lang") is not None:
                p.append("%s: /okd lang fi still sets a language" % cls.lower())
        for f in sorted(os.listdir(ADDON)):
            if f.endswith(".lua") and not f.startswith("QuestData"):
                if re.search("[\u00e4\u00f6\u00c4\u00d6]", read(os.path.join(ADDON, f))):
                    p.append("%s: Finnish letters" % f)
        return p

    @S.test("druid: rooted, the HUD says Shift+G breaks free; from caster form Ctrl+G brings you back")
    def _():
        p = []
        lua = new_lua()
        set_class(lua, "DRUID", 11, 22, druid_spells(22))
        lua.execute("STUB.buffs = {}")
        ns, errs = load_addon(lua)
        p += errs
        fire, tick = lua.eval("STUB.fire"), lua.eval("STUB.tick")
        for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
            p += lua_list(fire(e, "OneKeyDruid"))
        p += lua_list(tick(4, 0.25))
        attrs = macro_attrs(lua)
        free = next((v for k, v in attrs.items() if "Free" in k or "free" in k), "")
        hide = next((v for k, v in attrs.items() if "Hide" in k or "hide" in k), "")
        # Forever has no powershifting: the key swaps forms
        # Forever has no powershifting: the key swaps forms. In a fight it is one
        # way, into the bear, and as a bear it hits (pressed 69 times on 24.11.)
        if free.strip().split("\n") != ["/startattack [combat]",
                "/cast [combat,noform:1] Bear Form; [combat] Swipe; [nocombat,form:3] Bear Form; [nocombat] Cat Form",
                "/cast [combat,form:1] !Maul"]:
            p.append("break-free key: in a fight the bear and then its hit, out of a fight the swap: %r" % free)
        if "/cancelform" not in hide:
            p.append("Ctrl+G does not bring you back to caster form: %r" % hide)
        # caster form, in combat, rooted
        lua.execute('STUB.targetName = "Thistlefur Shaman" STUB.targetLevel = 23 STUB.form = 0')
        p += lua_list(fire("PLAYER_TARGET_CHANGED"))
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        lua.execute("STUB.combat = true STUB.rooted = true")
        p += lua_list(tick(3, 0.25))
        t = ns.DruidHud() or ""
        if "Shift+G" not in t:
            p.append("rooted in caster form, the HUD says %r" % t)
        # Shift+G: into cat form, the root is gone
        lua.execute("STUB.rooted = false STUB.form = 3")
        p += lua_list(fire("UPDATE_SHAPESHIFT_FORM"))
        p += lua_list(tick(3, 0.25))
        t = ns.DruidHud() or ""
        if "Ctrl+G" not in t:
            p.append("after breaking free from caster form, the HUD says %r" % t)
        p += lua_list(tick(40, 0.25))
        if "Ctrl+G" in (ns.DruidHud() or ""):
            p.append("the back-to-caster hint stays too long")
        return p

    @S.test("druid: log of 20.11. (Faerie Fire once, Ctrl+F guard, health after a death)")
    def _():
        p = []
        lua = new_lua()
        nsl, _ = load_addon(lua, ["Logic.lua"])
        for level in (20, 23, 32, 40):
            for sc in (True, False):
                fight = druid_macros(lua, nsl, level, "cat", sc).fight
                seqs = [l for l in fight.split("\n") if l.startswith("/castsequence [form:3]")]
                seq = seqs[0] if seqs else ""
                # Faerie Fire opens the cat sequence (a line after it is never
                # reached: no energy stops the macro), once per two rounds
                if "reset=target Faerie Fire" not in seq:
                    p.append("level %d selfcast %s: Faerie Fire does not open the cat sequence: %r" % (level, sc, seq))
                fins = len(re.findall(r"\b(Rip|Ferocious Bite)\b", seq))
                if 20 <= level < 32 and not sc and fins < 2:
                    p.append("level %d: one round per Faerie Fire (it comes back every round): %r" % (level, seq))
                acts = [l for l in fight.split("\n") if l.startswith(("/cast", "/use"))]
                if acts and acts[-1] != seq:
                    p.append("level %d: a line after the cat sequence is never reached: %r" % (level, acts[-1]))
                if "nocombat,harm] Wrath" not in fight:
                    p.append("level %d selfcast %s: the Wrath pull fell out" % (level, sc))
        # Ctrl+F follows the pull guard; health after a resurrection
        lua = new_lua()
        set_class(lua, "DRUID", 11, 23, druid_spells(23))
        # buffed and in cat form: the key is down to targeting and fighting
        lua.execute('STUB.buffs = { ["Mark of the Wild"] = true, ["Thorns"] = true } STUB.form = 3')
        ns, errs = load_addon(lua)
        p += errs
        fire, tick = lua.eval("STUB.fire"), lua.eval("STUB.tick")
        for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
            p += lua_list(fire(e, "OneKeyDruid"))
        p += lua_list(tick(4, 0.25))

        def behind():
            a = macro_attrs(lua)
            return next((v for k, v in a.items() if "Behind" in k or "behind" in k), None)
        before = behind()
        if not before:
            p.append("no Ctrl+F macro to start with")
        lua.execute('STUB.targetName = "Taskmaster Whipfang" STUB.targetLevel = 22 STUB.targetClass = "rareelite"')
        p += lua_list(fire("PLAYER_TARGET_CHANGED"))
        p += lua_list(tick(4, 0.25))
        if behind():
            p.append("Ctrl+F still opens on a rare elite: %r (HUD %r)" % (behind(), ns.DruidHud()))
        lua.execute('STUB.targetClass = "normal" STUB.targetName = "Venture Co. Operator" STUB.targetLevel = 21')
        p += lua_list(fire("PLAYER_TARGET_CHANGED"))
        p += lua_list(tick(4, 0.25))
        if behind() != before:
            p.append("Ctrl+F did not come back on a normal mob")
        lua.execute("STUB.targetName = nil")
        p += lua_list(fire("PLAYER_DEAD"))
        p += lua_list(fire("PLAYER_UNGHOST"))
        p += lua_list(tick(2, 0.25))
        main = macro_attrs(lua).get("OneKeyDruidButton:macrotext", "")
        if "Regrowth" not in main and "Healing Touch" not in main and "Rejuvenation" not in main and "item:" not in main:
            p.append("after a corpse run (half health) F does not heal or rest: %r" % main[:80])
        return p

    @S.test("logic: a cat with a target keeps its form for a Mark with time left; party members get the Mark")
    def _():
        p = []
        lua = new_lua()
        ns, errs = load_addon(lua, ["Logic.lua"])
        p += errs
        D = lua.eval("""function(L, form, target, motw, motwAny, party)
            local cfg = {}
            for k, v in pairs(L.DEFAULTS) do cfg[k] = v end
            local s = { cfg = cfg, known = { ht = true, motw = true, thorns = true },
                buffs = { motw = motw, motwAny = motwAny, thorns = true }, target = target, mode = "cat",
                form = form, partyMotw = party, mana = nil, hp = nil }
            local a, b, c = L.Decide(s)
            return tostring(a) .. ":" .. tostring(b) .. ":" .. tostring(c)
        end""")
        r = D(ns.Logic, "cat", "hostile", False, True, None)
        if not r.startswith("attack"):
            p.append("cat, target, Mark running out: %s (should keep fighting in form)" % r)
        r = D(ns.Logic, "cat", "hostile", False, False, None)
        if not r.startswith("buff:motw"):
            p.append("cat, target, no Mark at all: %s (should put it back)" % r)
        r = D(ns.Logic, "cat", "none", False, True, None)
        if not r.startswith("buff:motw"):
            p.append("no target, Mark running out: %s (should renew)" % r)
        r = D(ns.Logic, "none", "hostile", True, True, "party2")
        if r != "buff:motw:party2":
            p.append("a party member without the Mark: %s" % r)
        r = D(ns.Logic, "cat", "hostile", True, True, "party2")
        if r.startswith("buff"):
            p.append("a cat with a target leaves its form for a party buff: %s" % r)
        m = ns.Logic.ActionMacro("buff", "Mark of the Wild", None, "", "party2")
        if "/cast [@party2] Mark of the Wild" not in m:
            p.append("party buff macro: %r" % m)
        m = ns.Logic.ActionMacro("buff", "Mark of the Wild", None, "", "raid7")
        if "[@player]" not in m:
            p.append("a unit that is not party1-4 must not reach the macro: %r" % m)
        return p

    @S.test("logic: no heal at full health before a tough pull; buffs come first")
    def _():
        p = []
        lua = new_lua()
        ns, errs = load_addon(lua, ["Logic.lua"])
        p += errs
        D = lua.eval("""function(L, deficit, expect, motw)
            local cfg = {}
            for k, v in pairs(L.DEFAULTS) do cfg[k] = v end
            local s = { cfg = cfg, known = { ht = true, regrowth = true, rejuv = true, motw = true, thorns = true },
                buffs = { motw = motw, thorns = motw }, target = "hostile", mode = "cat",
                deficit = deficit, maxhp = 1000, expect = expect, mana = nil, hp = nil, mana_est = 80 }
            local a, b = L.Decide(s)
            return tostring(a) .. ":" .. tostring(b)
        end""")
        r = D(ns.Logic, 0, 700, False)
        if r.startswith("heal"):
            p.append("full health, tough mob, no buffs: %s (should buff)" % r)
        r = D(ns.Logic, 50, 700, True)
        if r.startswith("heal"):
            p.append("5 %% missing, tough mob: %s (should not heal)" % r)
        r = D(ns.Logic, 400, 400, True)
        if not r.startswith("heal"):
            p.append("40 %% missing before a tough mob: %s (should heal)" % r)
        return p

    @S.test("druid: G is Rejuvenation with the potion, then the bear and Nature's Grasp as the last line, also on its cooldown")
    def _():
        p = []
        lua = new_lua()
        nsl, _ = load_addon(lua, ["Logic.lua"])
        o = druid_macros(lua, nsl, 23, "cat")
        g, plain = o.sosGrasp or "", o.sos or ""
        lines = g.split("\n")
        want = ["/cancelform [form:3]",
                "/castsequence [@player,noform:1] reset=20/combat Rejuvenation, null",
                "/castsequence [combat] reset=combat item:118, null",
                "/cast [noform] Bear Form",
                "/castsequence [combat,form:1] reset=combat Nature's Grasp, null"]
        if lines != want:
            p.append("G with Grasp is %r" % lines)
        # the bear is a line of its own behind the heal and the potion: after
        # Alt+G's cat a press of G is the bear again, not a caster with a
        # dead key (review of 0.50.0); the potion once, so it cannot stop it
        if plain.split("\n") != want[:4]:
            p.append("G without Grasp is %r" % plain)
        # a potion on its cooldown fails and stops the macro: in G with Grasp
        # no plain /use comes before the bear's Nature's Grasp, or every press
        # after the drink stops short of it (review of 0.49.3); the bear too
        for mode in ("cat", "bear"):
            gl = (druid_macros(lua, nsl, 23, mode).sosGrasp or "").split("\n")
            at = next((i for i, l in enumerate(gl) if l == "/castsequence [combat,form:1] reset=combat Nature's Grasp, null"), None)
            if at is None:
                p.append("%s: G with Grasp has no bear Nature's Grasp: %r" % (mode, gl))
            elif any(l.startswith("/use ") for l in gl[:at]):
                p.append("%s: a /use before the bear's Nature's Grasp in G: %r" % (mode, gl))
        # Core: the fight start picks the version
        lua = new_lua()
        set_class(lua, "DRUID", 11, 23, druid_spells(23))
        lua.execute('STUB.buffs = { ["Mark of the Wild"] = true, ["Thorns"] = true } STUB.form = 3')
        ns, errs = load_addon(lua)
        p += errs
        fire, tick = lua.eval("STUB.fire"), lua.eval("STUB.tick")
        for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
            p += lua_list(fire(e, "OneKeyDruid"))
        p += lua_list(tick(4, 0.25))

        def sos():
            a = macro_attrs(lua)
            return next((v for k, v in a.items() if "Sos" in k or "SOS" in k or "sos" in k), "")
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        if "Nature's Grasp" not in sos():
            p.append("fight start, Grasp ready: G lacks it: %r" % sos())
        lua.execute("STUB.combat = true")
        p += lua_list(tick(2, 0.25))
        if "NATURE'S GRASP" in str(ns.DruidHud() or ""):
            p.append("the HUD names Nature's Grasp before it is cast: %r" % ns.DruidHud())
        p += lua_list(lua.eval("STUB.castDone")(16689))
        p += lua_list(tick(2, 0.25))
        # REQ-100: the roots hold the attacker next to you; say to step away
        if "NATURE'S GRASP UP" not in str(ns.DruidHud() or ""):
            p.append("Nature's Grasp is up and the HUD does not say to step back: %r" % ns.DruidHud())
        p += lua_list(tick(40, 0.25))
        if "NATURE'S GRASP UP" in str(ns.DruidHud() or ""):
            p.append("the Nature's Grasp hint is still up after 10 s: %r" % ns.DruidHud())
        lua.execute("STUB.combat = false")
        p += lua_list(fire("PLAYER_REGEN_ENABLED"))
        p += lua_list(tick(4, 0.25))
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        # 0.55.0 (owner, 20.12.: "Nature's Grasp does not go off from G"): it
        # is the last line, so on its cooldown it fails after everything else
        # has gone off and stops nothing. Left out, a fight that began within
        # a minute of the last one had no Grasp on G for its whole length.
        if not sos().endswith("Nature's Grasp, null"):
            p.append("next fight within a minute: G lost Grasp as its last line: %r" % sos())
        return p

    @S.test("druid: cat finishers are Rip first, then Ferocious Bite once it is learned")
    def _():
        p = []
        lua = new_lua()
        nsl, _ = load_addon(lua, ["Logic.lua"])
        for lvl in (23, 25, 40):
            f = druid_macros(lua, nsl, lvl, "cat").fight or ""
            seq = next((l for l in f.split("\n") if l.startswith("/castsequence") and "Claw" in l), "")
            if len(f) > 255:
                p.append("level %d: F is %d characters" % (lvl, len(f)))
            rip, fb = seq.find("Rip"), seq.find("Ferocious Bite")
            if lvl < 24 and fb >= 0:
                p.append("level %d: Ferocious Bite before it is learned: %r" % (lvl, seq))
            if lvl >= 24 and not (0 <= rip < fb):
                p.append("level %d: want Rip, then Ferocious Bite: %r" % (lvl, seq))
            # the Bite gets three Claws behind it (22.11.: two were too few)
            if lvl >= 24 and seq[rip:fb].count("Claw") < 3:
                p.append("level %d: fewer than three Claws before the Bite: %r" % (lvl, seq))
        return p

    @S.test("druid: a camp of enemies near the target holds the pull key (death of 21.11. evening)")
    def _():
        p = []
        lua = new_lua()
        set_class(lua, "DRUID", 11, 25, druid_spells(25))
        lua.execute("""STUB.buffs = { ["Mark of the Wild"] = true, ["Thorns"] = true }
            STUB.plates = 0
            C_NamePlate.GetNamePlates = function()
              local t = {} for i = 1, STUB.plates do t[i] = { namePlateUnitToken = "nameplate" .. i } end return t end
            local ca, ul = UnitCanAttack, UnitLevel
            UnitCanAttack = function(a, b) if tostring(b):find("^nameplate") then return true end return ca(a, b) end
            UnitLevel = function(u) if tostring(u):find("^nameplate") then return 23 end return ul(u) end
            local ir = C_Spell.IsSpellInRange
            C_Spell.IsSpellInRange = function(s, u) if tostring(u):find("^nameplate") then return true end return ir(s, u) end""")
        ns, errs = load_addon(lua)
        p += errs
        fire, tick = lua.eval("STUB.fire"), lua.eval("STUB.tick")
        for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
            p += lua_list(fire(e, "OneKeyDruid"))
        p += lua_list(tick(4, 0.25))
        lua.execute('STUB.targetName = "Mosshide Trapper" STUB.targetLevel = 23')
        for plates, want in ((7, "DO NOT PULL: 7 more"), (2, "careful, 2 more"), (0, None)):
            lua.execute("STUB.plates = %d" % plates)
            p += lua_list(fire("PLAYER_TARGET_CHANGED"))
            p += lua_list(tick(1, 0.25))
            label = str(ns.DruidHud() or "")
            if want and want not in label:
                p.append("%d enemies close: label %r, want %r" % (plates, label, want))
            if not want and ("more mobs" in label or "PULL" in label):
                p.append("no camp, still a warning: %r" % label)
        lua.execute("OneKeyDruidDB.brave = true STUB.plates = 7")
        p += lua_list(fire("PLAYER_TARGET_CHANGED"))
        p += lua_list(tick(1, 0.25))
        if "DO NOT PULL" in str(ns.DruidHud() or ""):
            p.append("/okd brave on still holds the key at a camp")
        return p

    @S.test("druid: G fits the mana left after the pull (death in the log of 21.11.)")
    def _():
        p = []
        lua = new_lua()
        nsl, _ = load_addon(lua, ["Logic.lua"])
        # level 24 costs as the client gives them; 700 mana at most
        costs = "form=180,cat=180,bear=180,rejuv=105,wrath=55,moonfire=75,grasp=50,ff=60"
        poor = "{cost={%s},est=700,max=700}" % costs
        o = druid_macros(lua, nsl, 24, "cat", mana=poor)
        # REQ-99 (owner, 15.12.: "G as a feral still does not root"): these
        # are a level 22-24 cat's real numbers, and until 0.49.3 G had no
        # Nature's Grasp at all with them. Now: the bear, the potion once,
        # and Nature's Grasp in the bear as the last line; never out of form
        gl = (o.sosGrasp or "").split("\n")
        if gl != ["/cast [form:3][noform] Bear Form", "/castsequence [combat] reset=combat item:118, null", "/castsequence [combat,form:1] reset=combat Nature's Grasp, null"]:
            p.append("a cat short of mana: G with Grasp is %r" % gl)
        # in every mode and at every level with the bear, Nature's Grasp is
        # only ever cast in the bear, as the last line, once a fight
        for lvl in (10, 16, 22, 33, 44, 60):
            for mode in ("cat", "bear"):
                for mana in (poor, None):
                    kw = dict(mana=mana) if mana else {}
                    o3 = druid_macros(lua, nsl, lvl, mode, **kw)
                    gl = (o3.sosGrasp or "").split("\n")
                    if gl[-1] != "/castsequence [combat,form:1] reset=combat Nature's Grasp, null" or sum("Nature's Grasp" in l for l in gl) != 1:
                        p.append("level %d %s: Nature's Grasp is not G's last line in the bear: %r" % (lvl, mode, gl))
                    if "Nature's Grasp" in (o3.sos or ""):
                        p.append("level %d %s: G without Grasp has it: %r" % (lvl, mode, o3.sos))
                    if len(o3.sosGrasp or "") > 255:
                        p.append("level %d %s: G with Grasp is %d characters" % (lvl, mode, len(o3.sosGrasp)))
        # mana proven short of the bear and Grasp: Grasp stays in G as the
        # last line (0.55.3, REQ-120: the log of 20.12. had G go to the bear
        # twice with no Grasp and a death the second time; a last line that
        # the mana cannot pay for fails without stopping anything)
        broke = "{cost={%s},est=100,ub=105,max=700}" % costs
        o3 = druid_macros(lua, nsl, 24, "cat", mana=broke)
        gl3 = (o3.sosGrasp or "").split("\n")
        if gl3[-1] != "/castsequence [combat,form:1] reset=combat Nature's Grasp, null":
            p.append("mana proven short of the bear and Grasp, and G has no Grasp as its last line: %r" % o3.sosGrasp)
        if "/cancelform" in (o.sos or ""):
            p.append("G leaves cat form with no mana for the bear after: %r" % o.sos)
        if "/cast [form:3][noform] Bear Form" not in (o.sos or ""):
            p.append("a cat with no mana to spare does not go straight into the bear: %r" % o.sos)
        # short of mana with a mana potion: the potion once, then the bear,
        # and no healing potion behind it (they share a cooldown)
        o = druid_macros(lua, nsl, 24, "cat", mana=poor, extra="manaPotion=3827")
        want = ["/castsequence [combat] reset=combat item:3827, null", "/cast [form:3][noform] Bear Form"]
        if (o.sos or "").split("\n") != want:
            p.append("G short of mana with a mana potion is %r" % o.sos)
        rich = "{cost={%s},est=2000,max=2000}" % costs
        o = druid_macros(lua, nsl, 24, "cat", mana=rich)
        if not o.sosGrasp or "/cancelform" not in (o.sos or ""):
            p.append("with mana enough G should heal and Grasp: %r / %r" % (o.sos, o.sosGrasp))
        return p

    @S.test("druid: Alt+G runs - the cat and then Dash when Dash is ready as the fight starts, else Travel Form or the cat")
    def _():
        p = []
        lua = new_lua()
        nsl, _ = load_addon(lua, ["Logic.lua"])
        GR = "/castsequence [combat] reset=combat Nature's Grasp, null"
        o = druid_macros(lua, nsl, 30, "cat", forms="{B=1,A=2,C=3,T=4}")
        # Dash once a fight (a plain cast on its cooldown would stop the macro
        # before Nature's Grasp) and Nature's Grasp the last line (0.55.0)
        if (o.run or "").split("\n") != ["/cast [noform:3] Cat Form", "/castsequence [combat,form:3] reset=combat Dash, null", GR]:
            p.append("Alt+G with Dash is %r" % o.run)
        if o.runSlow != "/cast [outdoors,noform:4] Travel Form; [indoors,noform:3] Cat Form\n" + GR:
            p.append("Alt+G without Dash at 30 is %r" % o.runSlow)
        o = druid_macros(lua, nsl, 24, "cat")
        if o.run or o.runSlow != "/cast [noform:3] Cat Form\n" + GR:
            p.append("level 24 (no Dash, no Travel Form): %r / %r" % (o.run, o.runSlow))
        # before the cat (10.12.: a bear at 16 with two mobs, G did nothing,
        # a death): Alt+G leaves the form and roots, again on each press.
        # Nature's Grasp is on G there, not on this key (0.55.0)
        o = druid_macros(lua, nsl, 14, "bear")
        # the bear is left only with a live enemy targeted; never the
        # swimming or travel form
        if o.run or o.runSlow != "/cancelform [form:1,harm,nodead,combat]\n/cast [harm,nodead,combat] Entangling Roots":
            p.append("Alt+G before the cat: %r / %r" % (o.run, o.runSlow))
        # mana proven short: no roots and no Nature's Grasp on the key (a
        # caster in melee with no mana for the bear is worse than the bear)
        poor = "{cost={rejuv=40, wrath=30, moonfire=40, form=90, bear=90, grasp=50, roots=55}, est=60, ub=70, max=400}"
        o2 = druid_macros(lua, nsl, 16, "bear", mana=poor)
        if o2.runSlow:
            p.append("mana short and Alt+G still leaves the bear: %r" % o2.runSlow)
        # mana proven short of the cat and Grasp: the cat alone, no Grasp line
        broke = "{cost={form=180,cat=180,bear=180,rejuv=105,wrath=55,moonfire=75,grasp=50,ff=60},est=100,ub=105,max=700}"
        o4 = druid_macros(lua, nsl, 30, "cat", mana=broke, forms="{B=1,A=2,C=3,T=4}")
        if "Nature" in (o4.run or "") or "Nature" in (o4.runSlow or ""):
            p.append("mana proven short and the run key has Grasp: %r / %r" % (o4.run, o4.runSlow))
        # no roots known (below 8): no key
        o = druid_macros(lua, nsl, 6, "caster")
        if o.run or o.runSlow:
            p.append("a druid with neither roots nor the cat has a run key: %r" % o.runSlow)
        for lvl in (26, 30, 40):
            o = druid_macros(lua, nsl, lvl, "cat", forms="{B=1,A=2,C=3,T=4}")
            for m in (o.run, o.runSlow):
                ls = m.split("\n")
                # nothing that can fail before the form; Grasp is only ever last
                if "Dash" in ls[0] or len(m) > 255 or "item:" in m or any("Nature" in l for l in ls[:-1]) or "Nature" not in ls[-1]:
                    p.append("level %d: something that can fail stands before the form, no Grasp last, or too long: %r" % (lvl, m))
        # in the client: bound to Alt+G, and the Dash variant only when Dash is ready
        lua = new_lua()
        set_class(lua, "DRUID", 11, 27, druid_spells(27))
        lua.execute('STUB.buffs = { ["Mark of the Wild"] = true, ["Thorns"] = true } STUB.form = 3')
        ns, errs = load_addon(lua)
        p += errs
        fire, tick = lua.eval("STUB.fire"), lua.eval("STUB.tick")
        for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
            p += lua_list(fire(e, "OneKeyDruid"))
        p += lua_list(tick(6, 0.25))
        for cmd in ("bind F", "sos G"):
            lua.eval("STUB.slash")(cmd)
        if lua.eval('STUB.bindings["ALT-G"]') != "OneKeyDruidRun":
            p.append("Alt+G is bound to %r; keys %r" % (lua.eval('STUB.bindings["ALT-G"]'), sorted(str(k) for k in lua.eval("STUB.bindings").keys())))
        run = lambda: macro_attrs(lua).get("OneKeyDruidRun:macrotext", "")
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        if "Dash" not in run():
            p.append("Dash is ready and not on Alt+G: %r" % run())
        lua.execute("STUB.combat = false")
        p += lua_list(fire("PLAYER_REGEN_ENABLED"))
        lua.execute('STUB.cds = STUB.cds or {} STUB.cds["Dash"] = { start = STUB.now, dur = 300 }')
        p += lua_list(tick(2, 0.25))
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        if "Dash" in run() or "Cat Form" not in run():
            p.append("Dash on its cooldown as the fight starts is still on Alt+G: %r" % run())
        # an elite in the fight: the HUD names the run key
        lua.execute('STUB.combat = true STUB.targetClass = "elite" STUB.targetName = "Blackrock Sentry" STUB.targetLevel = 22 STUB.shown = {}')
        p += lua_list(tick(4, 0.25))
        if not any("ELITE: Alt+G runs" in t for t in lua_list(lua.eval("STUB.shown"))):
            p.append("an elite in the fight and no hint to run: %r" % lua_list(lua.eval("STUB.shown"))[-4:])
        shown = lambda: lua_list(lua.eval("STUB.shown"))
        lua.execute('STUB.targetClass = "normal" STUB.shown = {}')
        p += lua_list(tick(4, 0.25))
        if any("ELITE" in t for t in shown()):
            p.append("the elite hint stays on an ordinary mob")
        # a secret answer names no key and raises nothing; nor does a friendly elite
        lua.execute('STUB.targetClass = STUB_secret() STUB.shown = {}')
        p += lua_list(tick(4, 0.25))
        lua.execute('STUB.targetClass = "elite" local ca = UnitCanAttack UnitCanAttack = function() return false end STUB.ca = ca')
        p += lua_list(tick(4, 0.25))
        if any("ELITE" in t for t in shown()):
            p.append("the elite hint from a secret answer or on a friendly target")
        lua.execute("UnitCanAttack = STUB.ca")
        # after the first seconds the elite hint gives way
        p += lua_list(tick(40, 0.25))
        lua.execute("STUB.shown = {}")
        p += lua_list(tick(4, 0.25))
        if any("ELITE" in t for t in shown()):
            p.append("the elite hint still covers the other hints ten seconds into the fight")
        # three attackers: the HUD names both keys
        lua.execute("""STUB.targetClass = "normal" STUB.shown = {}
            C_NamePlate.GetNamePlates = function()
              local t = {} for i = 1, 3 do t[i] = { namePlateUnitToken = "nameplate" .. i } end return t end
            local ca = UnitCanAttack
            UnitCanAttack = function(a, b) if tostring(b):find("^nameplate") then return true end return ca(a, b) end
            UnitThreatSituation = function() return 3 end UnitAffectingCombat = function() return true end""")
        p += lua_list(tick(4, 0.25))
        if not any("3 ENEMIES: Alt+G runs (G to stand)" in t for t in shown()):
            p.append("three attackers and no hint to run: %r" % shown()[-3:])
        lua.execute("STUB.combat = false")
        p += lua_list(fire("PLAYER_REGEN_ENABLED"))
        lua.execute("STUB.combat = true")
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        # cooldowns the client keeps secret: Dash is counted from the player's own cast
        lua.execute("""STUB.combat = false
            C_Spell.GetSpellCooldown = function() return { startTime = STUB_secret(), duration = STUB_secret() } end""")
        p += lua_list(fire("PLAYER_REGEN_ENABLED"))
        p += lua_list(tick(1300, 0.25))
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        if "Dash" not in run():
            p.append("secret cooldowns and no Dash cast for five minutes: Dash is not on Alt+G: %r" % run())
        p += lua_list(lua.eval("STUB.castDone")(1850))
        p += lua_list(fire("PLAYER_REGEN_ENABLED"))
        p += lua_list(tick(8, 0.25))
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        if "Dash" in run():
            p.append("secret cooldowns: Dash was cast seconds ago and is on Alt+G again: %r" % run())
        # level 16, a bear, two mobs (the death of 10.12.): Alt+G is the way
        # out with Nature's Grasp when it is ready, roots alone when not, and
        # the HUD points there instead of to G (only a potion in bear form)
        lua = new_lua()
        set_class(lua, "DRUID", 11, 16, druid_spells(16))
        lua.execute('STUB.buffs = { ["Mark of the Wild"] = true, ["Thorns"] = true } STUB.form = 1')
        ns, errs = load_addon(lua)
        p += errs
        fire, tick = lua.eval("STUB.fire"), lua.eval("STUB.tick")
        for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
            p += lua_list(fire(e, "OneKeyDruid"))
        p += lua_list(tick(6, 0.25))
        for cmd in ("bind F", "sos G"):
            lua.eval("STUB.slash")(cmd)
        run = lambda: str(macro_attrs(lua).get("OneKeyDruidRun:macrotext", ""))
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        # 0.49.3: Nature's Grasp is on G in bear form (Forever casts it in a
        # form), so Alt+G is the roots alone
        if "Nature's Grasp" in run() or "Entangling Roots" not in run():
            p.append("level 16, Nature's Grasp ready: Alt+G is %r" % run())
        if "Nature's Grasp" not in str(macro_attrs(lua).get("OneKeyDruidSOS:macrotext", "")):
            p.append("level 16 bear, Nature's Grasp ready: G lacks it")
        lua.execute("""STUB.combat = true STUB.shown = {} STUB.targetName = "Murloc Warrior" STUB.targetLevel = 16 STUB.targetClass = "normal"
            C_NamePlate.GetNamePlates = function()
              local t = {} for i = 1, 2 do t[i] = { namePlateUnitToken = "nameplate" .. i } end return t end
            local ca = UnitCanAttack
            UnitCanAttack = function(a, b) if tostring(b):find("^nameplate") then return true end return ca(a, b) end
            UnitThreatSituation = function() return 3 end UnitAffectingCombat = function() return true end""")
        p += lua_list(tick(4, 0.25))
        shown = lambda: lua_list(lua.eval("STUB.shown"))
        if not any("2 enemies: Shift+F stops one, Alt+G if it gets bad" in t for t in shown()):
            p.append("a bear with two mobs is not pointed to Alt+G: %r" % shown()[-3:])
        lua.execute('STUB.combat = false STUB.cds = STUB.cds or {} STUB.cds["Nature\'s Grasp"] = { start = STUB.now, dur = 60 }')
        p += lua_list(fire("PLAYER_REGEN_ENABLED"))
        p += lua_list(tick(2, 0.25))
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        if "Nature's Grasp" in run() or "Entangling Roots" not in run():
            p.append("Nature's Grasp on its cooldown as the fight starts: Alt+G is %r" % run())
        # three before the cat: the HUD says what the key does (roots one)
        lua.execute("""STUB.shown = {} STUB.combat = true
            C_NamePlate.GetNamePlates = function()
              local t = {} for i = 1, 3 do t[i] = { namePlateUnitToken = "nameplate" .. i } end return t end""")
        p += lua_list(tick(4, 0.25))
        if not any("3 ENEMIES: Alt+G roots one, walk off (G to stand)" in t for t in shown()):
            p.append("three enemies before the cat: %r" % shown()[-3:])
        lua.execute("""C_NamePlate.GetNamePlates = function()
              local t = {} for i = 1, 2 do t[i] = { namePlateUnitToken = "nameplate" .. i } end return t end""")
        # Nature's Grasp on one key a fight: in bear form on the run key, from
        # caster form on G (on both, G could use it and the run key's step
        # would fail on the cooldown and never reach the roots)
        sos = lambda: str(macro_attrs(lua).get("OneKeyDruidSOS:macrotext", ""))
        lua.execute('STUB.combat = false STUB.cds["Nature\'s Grasp"] = nil')
        p += lua_list(fire("PLAYER_REGEN_ENABLED"))
        p += lua_list(tick(300, 0.25))
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        if "Nature's Grasp" in run() or "Nature's Grasp" not in sos():
            p.append("in bear form Nature's Grasp is not on G alone: %r / %r" % (run(), sos()))
        lua.execute('STUB.combat = false STUB.form = 0')
        p += lua_list(fire("PLAYER_REGEN_ENABLED"))
        p += lua_list(tick(4, 0.25))
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        if "Nature's Grasp" in run() or "Nature's Grasp" not in sos():
            p.append("from caster form Nature's Grasp is not on G alone: %r / %r" % (run(), sos()))
        p += lua_list(lua.eval("STUB.violations") and lua_list(lua.eval("STUB.violations")) or [])
        return p

    @S.test("druid: the usual sequence and the one with more combo points take turns on ordinary mobs, the log notes which ran, and the analyser compares them")
    def _():
        p = []
        lua = new_lua()
        nsl, _ = load_addon(lua, ["Logic.lua"])
        for lvl in (28, 32, 40):
            o = druid_macros(lua, nsl, lvl, "cat")
            a = [l for l in o.fight.split("\n") if l.startswith("/castsequence [form:3]")]
            b = [l for l in (o.fightBite or "").split("\n") if l.startswith("/castsequence [form:3]")]
            if not a or not b:
                p.append("level %d: no second finisher plan: %r" % (lvl, o.fightBite))
                continue
            if "Rip" not in a[0] or b[0].count("Rip") != 1 or b[0].count("Ferocious Bite") != 1:
                p.append("level %d: the plans do not both have Rip and the Bite: %r / %r" % (lvl, a[0], b[0]))
            if not b[0].endswith("reset=target Rake, Claw, Claw, Claw, Rip, Claw, Claw, Claw, Claw, Ferocious Bite"):
                p.append("level %d: plan B is not Rake, three Claws, Rip, four Claws, the Bite: %r" % (lvl, b[0]))
            if len(o.fightBite) > 255 or o.fightBite.replace(b[0], "") != o.fight.replace(a[0], ""):
                p.append("level %d: the Bite plan differs from the Rip plan in more than the sequence, or is too long" % lvl)
        # a cat that went bear in the fight: F hits there too (Swipe; Maul before
        # Swipe is learned), on the Wrath line, and the Wrath pull stays
        for lvl in (20, 24, 28, 32, 36, 40):
            for sc in (True, False):
                o = druid_macros(lua, nsl, lvl, "cat", selfcast=sc)
                hit = [l for l in o.fight.split("\n") if "[form:1] Swipe" in l]
                if len(hit) != 1 or "Wrath" not in o.fight or len(o.fight) > 255:
                    p.append("level %d selfcast %s: a bear has no Swipe on F, or the Wrath pull fell out: %r" % (lvl, sc, o.fight))
                if o.fightBite and "[form:1] Swipe" not in o.fightBite:
                    p.append("level %d: the Bite plan has no Swipe for the bear" % lvl)
        if "[form:1] !Maul" not in druid_macros(lua, nsl, 12, "cat").fight and druid_macros(lua, nsl, 12, "cat").fight.count("Maul"):
            p.append("level 12: Maul for the bear is not bound to the bear form")
        for lvl in (36, 45, 60):
            o = druid_macros(lua, nsl, lvl, "cat")
            v = str(o.pvp or "")
            if "[form:3,nostealth] reset=target/combat" not in v or "[form:3,nostealth] reset=target/combat" not in str(o.pvpStealth or ""):
                p.append("level %d: the PvP sequence can fire out of our own stealth (no [nostealth]): %r" % (lvl, v))
            if "/cast [form:1] !Maul; [form:3,stealth] Pounce" not in v or "/cast [form:1] !Maul; [form:3,stealth] Pounce" not in str(o.pvpStealth or ""):
                p.append("level %d: a cat with Pounce that went bear in a duel has nothing on F: %r" % (lvl, v))
            if "[form:3,stealth] Pounce" not in v or "reset=target/combat Rake" not in v or "Faerie Fire" in v or "Ferocious Bite" not in v or len(v) > 255:
                p.append("level %d: the PvP macro is wrong (Pounce from stealth, no Faerie Fire, the Bite, 255): %r" % (lvl, v))
            w = str(o.pvpStealth or "")
            if "Pounce" not in w or "reset=target/combat Faerie Fire (Feral)(), Rake" not in w or len(w) > 255 or w.index("Pounce") > w.index("Faerie Fire"):
                p.append("level %d: the macro against stealth classes is wrong (Pounce, then Faerie Fire and Rake first, 255): %r" % (lvl, w))
        # before Pounce (0.47.0): the PvP chain all the same, opening from
        # stealth with the chain itself (no [nostealth]), Faerie Fire first
        # against a class that stealths
        for lvl in (26, 30, 34):
            o = druid_macros(lua, nsl, lvl, "cat")
            v, w = str(o.pvp or ""), str(o.pvpStealth or "")
            if "Pounce" in v or "nostealth" in v or "[form:3] reset=target/combat Rake" not in v or "Ferocious Bite" not in v or len(v) > 255:
                p.append("level %d: no PvP chain before Pounce, or a wrong one: %r" % (lvl, v))
            if "/cast [form:1] !Maul" not in v or "/cast [form:1] !Maul" not in w:
                p.append("level %d: a cat that went bear in a duel has nothing on F: %r" % (lvl, v))
            if not v.endswith("reset=target/combat Rake, Claw, Claw, Claw, Rip, Rake, Claw, Claw, Claw, Ferocious Bite"):
                p.append("level %d: the PvP chain does not put Rake on again after Rip: %r" % (lvl, v))
            if "reset=target/combat Faerie Fire (Feral)(), Rake" not in w or len(w) > 255:
                p.append("level %d: no chain against a stealth class before Pounce: %r" % (lvl, w))
        # REQ-101 (0.50.0): a cat before Rake and the Bite (20-23) has a
        # chain against a player too: Claws and Rip, no caster pull; Faerie
        # Fire first against a class that stealths
        o = druid_macros(lua, nsl, 22, "cat")
        v, w = str(o.pvp or ""), str(o.pvpStealth or "")
        if v.split("\n") != ["/targetenemy [noharm][dead]", "/cast [noform,harm,nodead] Cat Form", "/cast [form:1] !Maul",
                             "/castsequence [form:3] reset=target/combat Claw, Claw, Claw, Rip, Claw, Claw, Claw, Claw, Rip"]:
            p.append("level 22: the cat's chain against a player is %r" % v)
        if "reset=target/combat Faerie Fire (Feral)(), Claw" not in w or "Wrath" in w or len(w) > 255:
            p.append("level 22: the chain against a stealth class is %r" % w)
        if druid_macros(lua, nsl, 19, "cat").pvp:
            p.append("a cat's PvP chain before Cat Form is learned")
        if druid_macros(lua, nsl, 22, "cat").fightBite or druid_macros(lua, nsl, 30, "bear").fightBite:
            p.append("a second plan without both finishers, or for the bear")
        # in the client
        lua = new_lua()
        set_class(lua, "DRUID", 11, 28, druid_spells(28))
        lua.execute('STUB.buffs = { ["Mark of the Wild"] = true, ["Thorns"] = true } STUB.form = 3 STUB.targetName = "Wolf" STUB.targetLevel = 27 STUB.targetClass = "normal"')
        ns, errs = load_addon(lua)
        p += errs
        fire, tick = lua.eval("STUB.fire"), lua.eval("STUB.tick")
        for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
            p += lua_list(fire(e, "OneKeyDruid"))
        lua.eval("STUB.slash")("log on")
        p += lua_list(tick(6, 0.25))
        main = lambda: macro_attrs(lua).get("OneKeyDruidButton:macrotext", "")
        plan = lambda t: "B" if "Rake, Claw, Claw, Claw, Rip, Claw, Claw, Claw, Claw," in t else "A"
        # plan A, with Faerie Fire, by default (0.43.0); the turns on request

        def fight():
            p.extend(lua_list(tick(2, 0.25)))
            before = main()
            # as in the client: the event comes before the lockdown
            p.extend(lua_list(fire("PLAYER_REGEN_DISABLED")))
            lua.execute("STUB.combat = true")
            during = main()
            lua.execute("STUB.combat = false")
            p.extend(lua_list(fire("PLAYER_REGEN_ENABLED")))
            seq = lambda t: [l for l in t.split("\n") if l.startswith("/castsequence [form:3]")]
            if seq(before) and seq(before) != seq(during):
                p.append("the pull and the fight hold different sequences (the sequence would start twice): %r / %r" % (seq(before), seq(during)))
            return plan(during)

        notes = lambda: [l.split("|")[6] for l in lua_list(lua.eval("OneKeyDruidDB.lines")) if l.split("|")[1] == "C+"]
        first = [fight(), fight()]
        if first != ["A", "A"] or notes() != ["a", "a"]:
            p.append("without a setting the key does not hold plan A, with Faerie Fire: %r, noted %r" % (first, notes()))
        if "Faerie Fire" not in main():
            p.append("the default plan has no Faerie Fire: %r" % main())
        lua.eval("STUB.slash")("finisher test")
        got = [fight() for _ in range(4)]
        if sorted(got[:2]) != ["A", "B"] or got[:2] != got[2:]:
            p.append("the plans do not take turns: %r" % got)
        if notes()[2:] != got:
            p.append("the log notes %r, the key held %r" % (notes(), got))
        # no target as the fight starts (a mob came to you): still the turn's plan
        lua.execute("STUB.targetName = nil")
        if sorted([fight(), fight()]) != ["A", "B"]:
            p.append("with no target the plans do not take turns")
        lua.execute('STUB.targetName = "Wolf"')
        lua.execute('STUB.targetClass = "elite"')
        if [fight(), fight()] != ["A", "A"]:
            p.append("an elite gets plan B")
        lua.execute('STUB.targetClass = "normal" STUB.targetLevel = 30')
        if [fight(), fight()] != ["A", "A"]:
            p.append("a mob two levels above gets plan B")
        lua.execute("STUB.targetLevel = 27")
        lua.eval("STUB.slash")("finisher bite")
        if [fight(), fight()] != ["B", "B"]:
            p.append("/okd finisher bite does not hold plan B")
        lua.execute('STUB.targetClass = "elite"')
        if [fight(), fight()] != ["B", "B"]:
            p.append("/okd finisher bite does not hold plan B on an elite")
        lua.execute('STUB.targetClass = "normal"')
        lua.eval("STUB.slash")("finisher rip")
        if [fight(), fight()] != ["A", "A"]:
            p.append("/okd finisher rip does not hold Rip")
        # forced plans are noted with a small letter and stay out of the comparison
        # (0.48.0: an elite gets the bleed loop, "x")
        if notes()[8:] != ["x", "x", "a", "a", "b", "b", "b", "b", "a", "a"]:
            p.append("forced plans are not noted apart: %r" % notes()[8:])
        # another player as the target: the plan with no Faerie Fire and more combo points
        lua.execute('STUB.targetIsPlayer = true')
        fight(); fight()
        if "Rip, Rake, Claw, Claw, Claw, Ferocious Bite" not in main() or notes()[-2:] != ["p", "p"]:
            p.append("a player as the target does not get the PvP plan: %r, noted %r" % (plan(main()), notes()[-2:]))
        if "Faerie Fire" in main():
            p.append("PvP: Faerie Fire is on the key (it breaks nothing but costs a global): %r" % main())
        lua.execute('STUB.targetClassFile = "ROGUE"')
        fight(); fight()
        if notes()[-1] not in ("s", "p"):
            p.append("a rogue as the target: the fight is not noted as PvP: %r" % notes()[-1])
        lua.execute('STUB.targetClassFile = nil STUB.targetIsPlayer = false')
        if [fight(), fight()] != ["A", "A"]:
            p.append("the PvP plan stays on after the player is gone")
        # the analyser
        import importlib.util
        spec = importlib.util.spec_from_file_location("analyze_log", os.path.join(ROOT, "tools", "analyze_log.py"))
        al = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(al)

        def session(n, dps_a, dps_b, kind="normal", form="cat"):
            e, t = [["0.0", "S", "1", "28"]], 1.0
            for i in range(n):
                for plan_, dps in (("A", dps_a), ("B", dps_b)):
                    e += [[str(t), "C+", "Wolf", str(25 + i % 2), kind, form, plan_], [str(t + 15), "C-", "15", "100", "5", "1"],
                          [str(t + 16), "M", str(dps * 15), "100", "0", "1000"]]
                    t += 20
            return e

        r = al.finisher_test([session(25, 60, 70)])
        if r["A"]["fights"] != 25 or r["B"]["dps"] != 70 or "B (the Bite) is ahead" not in r["verdict"]:
            p.append("the analyser does not see the Bite ahead: %r" % r)
        forced = [[x if i != 6 else x.lower() for i, x in enumerate(l)] for l in session(40, 200, 10)]
        mixed = al.finisher_test([session(25, 60, 70), forced])
        if mixed["A"]["fights"] != 25 or "B (the Bite) is ahead" not in mixed["verdict"]:
            p.append("forced fights (small letters) are counted: %r" % mixed)
        if "not enough" not in al.finisher_test([session(5, 60, 90)])["verdict"]:
            p.append("ten fights decide the comparison")
        if "no clear difference" not in al.finisher_test([session(25, 60, 61)])["verdict"]:
            p.append("a 2 % difference is called a winner")
        if al.finisher_test([session(25, 60, 70, kind="elite")])["A"]["fights"] or al.finisher_test([session(25, 60, 70, form="none")])["B"]["fights"]:
            p.append("elite fights or fights started out of the cat are counted")
        return p

    @S.test("druid: the warnings are shown big, in the middle of the screen")
    def _():
        p = []
        lua = new_lua()
        set_class(lua, "DRUID", 11, 28, druid_spells(28))
        lua.execute('STUB.buffs = { ["Mark of the Wild"] = true, ["Thorns"] = true } STUB.form = 3 STUB.targetName = "Ogre" STUB.targetLevel = 27 STUB.targetClass = "elite"')
        ns, errs = load_addon(lua)
        p += errs
        fire, tick = lua.eval("STUB.fire"), lua.eval("STUB.tick")
        for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
            p += lua_list(fire(e, "OneKeyDruid"))
        for cmd in ("bind F", "sos G"):
            lua.eval("STUB.slash")(cmd)
        p += lua_list(tick(6, 0.25))
        big = lambda: ns.DruidAlert() or ""
        sizes = lua_list(lua.eval("STUB.fontSizes or {}"))
        if not any(s >= 30 for s in sizes):
            p.append("no text of 30 points or more is made: %r" % sizes)
        lua.execute("STUB.combat = true")
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        p += lua_list(tick(2, 0.25))
        if "ELITE: Alt+G runs" not in big():
            p.append("an elite in the fight, the big text says %r" % big())
        lua.execute('STUB.targetClass = "normal"')
        p += lua_list(tick(40, 0.25))
        if big():
            p.append("an ordinary fight and the big text says %r" % big())
        lua.execute("STUB.combat = false")
        p += lua_list(fire("PLAYER_REGEN_ENABLED"))
        p += lua_list(tick(2, 0.25))
        if big():
            p.append("out of the fight the big text stays: %r" % big())
        # in Prowl with an enemy picked: where the opener is
        lua.execute('STUB.buffs["Prowl"] = true')
        p += lua_list(tick(2, 0.25))
        if "Ctrl+F = Shred" not in big():
            p.append("in Prowl with an enemy picked the big text says %r (HUD %r)" % (big(), ns.DruidHud()))
        # the HUD switched off takes the big text with it
        lua.eval("STUB.slash")("hud off")
        p += lua_list(tick(2, 0.25))
        if big():
            p.append("/okd hud off leaves the big text on: %r" % big())
        lua.eval("STUB.slash")("hud on")
        p += lua_list(tick(2, 0.25))
        lua.eval("STUB.slash")("alert 0")
        p += lua_list(tick(2, 0.25))
        if big():
            p.append("/okd alert 0 leaves the big text on: %r" % big())
        lua.eval("STUB.slash")("alert 40")
        p += lua_list(tick(2, 0.25))
        if "Shred" not in big() or 40 not in lua_list(lua.eval("STUB.fontSizes")):
            p.append("/okd alert 40 does not bring the big text back at that size")
        return p

    @S.test("druid: a potion still cooling when the fight starts is left out of G")
    def _():
        p = []
        lua = new_lua()
        set_class(lua, "DRUID", 11, 23, druid_spells(23))
        lua.execute("""STUB.buffs = { ["Mark of the Wild"] = true, ["Thorns"] = true } STUB.form = 3
            C_Container.GetContainerNumSlots = function(b) return b == 0 and 1 or 0 end
            C_Container.GetContainerItemID = function() return 929 end
            C_Item.GetItemSpell = function() return "Healing Potion" end
            C_Item.GetItemInfo = function() return "Healing Potion", nil, nil, nil, 12 end""")
        ns, errs = load_addon(lua)
        p += errs
        fire, tick = lua.eval("STUB.fire"), lua.eval("STUB.tick")
        for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD", "BAG_UPDATE_DELAYED"):
            p += lua_list(fire(e, "OneKeyDruid"))
        p += lua_list(tick(6, 0.25))

        def sos():
            return next((v for k, v in macro_attrs(lua).items() if "os" in k.lower() and "sos" in k.lower()), "")
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        if "item:929" not in sos():
            p.append("a ready potion is not in G: %r" % sos())
        lua.execute("STUB.combat = false")
        p += lua_list(fire("PLAYER_REGEN_ENABLED"))
        p += lua_list(tick(2, 0.25))
        lua.execute("GetItemCooldown = function() return STUB.now - 10, 120, 1 end C_Container.GetItemCooldown = GetItemCooldown")
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        if "item:929" in sos():
            p.append("a potion on its cooldown is still in G: %r" % sos())
        return p

    @S.test("druid: Prowl on the bar becomes cat form + Prowl, once, out of combat")
    def _():
        p = []
        lua = new_lua()
        set_class(lua, "DRUID", 11, 23, druid_spells(23))
        lua.execute("STUB.buffs = {}")
        # the spellbook and a bar with Prowl in slot 5
        lua.execute("""STUB.book = {} local i = 0
            for id, name in pairs(STUB.names) do i = i + 1 STUB.book[i] = { name, 1, id } end
            STUB.bar[5] = 5215""")
        ns, errs = load_addon(lua)
        p += errs
        fire, tick = lua.eval("STUB.fire"), lua.eval("STUB.tick")
        for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
            p += lua_list(fire(e, "OneKeyDruid"))
        p += lua_list(tick(4, 0.25))
        body = lua.eval('STUB.macros["OKD Prowl"]') or ""
        if "/cast [noform:3] Cat Form; [nostealth] Prowl" not in body:
            p.append("no OKD Prowl macro, or a wrong one: %r" % body)
        # the second press leaves Prowl: the cast line first (its [nostealth]
        # keeps a press that has just prowled from cancelling it), the cancel
        # after it and only for a cat in stealth
        if body.split("\n")[1:] != ["/cast [noform:3] Cat Form; [nostealth] Prowl", "/cancelaura [form:3,stealth] Prowl"]:
            p.append("OKD Prowl: the second press does not leave stealth: %r" % body)
        # a macro from an older version with the wrong stance number is put right
        lua.execute('STUB.macros["OKD Prowl"] = "#showtooltip Prowl\\n/cast [noform:9] Cat Form; [nostealth] Prowl\\n/cancelaura [form:9,stealth] Prowl"')
        p += lua_list(fire("SPELLS_CHANGED"))
        p += lua_list(tick(4, 0.25))
        body = lua.eval('STUB.macros["OKD Prowl"]') or ""
        if "[noform:3] Cat Form" not in body:
            p.append("an old OKD Prowl macro was not put right: %r" % body)
        # the body of 0.55.0 (no cancel line) gets the cancel line too
        lua.execute('STUB.macros["OKD Prowl"] = "#showtooltip Prowl\\n/cast [noform:3] Cat Form; [nostealth] Prowl"')
        p += lua_list(fire("SPELLS_CHANGED"))
        p += lua_list(tick(4, 0.25))
        body = lua.eval('STUB.macros["OKD Prowl"]') or ""
        if not body.endswith("/cancelaura [form:3,stealth] Prowl"):
            p.append("the 0.55.0 OKD Prowl macro was not given the cancel line: %r" % body)
        if lua.eval("STUB.bar[5]") != "OKD Prowl":
            p.append("Prowl on the bar was not swapped: %r" % lua.eval("STUB.bar[5]"))
        for v in lua_list(lua.eval("STUB.violations")):
            p.append("taint: " + v)
        # put Prowl back by hand: the addon leaves it alone after that
        lua.execute("STUB.bar[5] = 5215")
        p += lua_list(fire("SPELLS_CHANGED"))
        p += lua_list(tick(4, 0.25))
        if lua.eval("STUB.bar[5]") != 5215:
            p.append("the addon swapped Prowl again after the player put it back")
        return p

    @S.test("druid: Prowl is swapped on a client without the old spellbook functions (21.11.)")
    def _():
        p = []
        lua = new_lua()
        set_class(lua, "DRUID", 11, 24, druid_spells(24))
        # the newer client: no GetSpellBookItemName / GetNumSpellTabs, only
        # C_SpellBook; and a second time with no spellbook at all
        lua.execute("""STUB.buffs = {} STUB.bar[5] = 5215
            GetSpellBookItemName, GetNumSpellTabs, GetSpellTabInfo = nil, nil, nil
            local ids = {} for id in pairs(STUB.names) do ids[#ids + 1] = id end
            C_SpellBook = {
              GetNumSpellBookSkillLines = function() return 1 end,
              GetSpellBookSkillLineInfo = function() return { itemIndexOffset = 0, numSpellBookItems = #ids } end,
              GetSpellBookItemName = function(i) return STUB.names[ids[i]], "Rank 1" end,
              GetSpellBookItemInfo = function(i) return { spellID = ids[i] } end }""")
        ns, errs = load_addon(lua)
        p += errs
        fire, tick = lua.eval("STUB.fire"), lua.eval("STUB.tick")
        for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
            p += lua_list(fire(e, "OneKeyDruid"))
        p += lua_list(tick(4, 0.25))
        if lua.eval("STUB.bar[5]") != "OKD Prowl":
            p.append("C_SpellBook client: Prowl not swapped: %r" % lua.eval("STUB.bar[5]"))
        lua2 = new_lua()
        set_class(lua2, "DRUID", 11, 24, druid_spells(24))
        lua2.execute("STUB.buffs = {} STUB.bar[7] = 5215 GetSpellBookItemName, GetNumSpellTabs = nil, nil C_SpellBook = nil")
        ns2, errs = load_addon(lua2)
        p += errs
        for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
            p += lua_list(lua2.eval("STUB.fire")(e, "OneKeyDruid"))
        p += lua_list(lua2.eval("STUB.tick")(4, 0.25))
        if lua2.eval("STUB.bar[7]") != "OKD Prowl":
            p.append("no spellbook API: Prowl not swapped by its name: %r" % lua2.eval("STUB.bar[7]"))
        e = lua2.eval("STUB.slash")("prowlkey on")
        if e:
            p.append("/okd prowlkey on: " + e)
        return p

    @S.test("druid: in water F holds Aquatic Form, on land the fighting form again")
    def _():
        p = []
        lua = new_lua()
        set_class(lua, "DRUID", 11, 23, druid_spells(23))
        lua.execute('STUB.buffs = { ["Mark of the Wild"] = true, ["Thorns"] = true } STUB.form = 3')
        ns, errs = load_addon(lua)
        p += errs
        fire, tick = lua.eval("STUB.fire"), lua.eval("STUB.tick")
        for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
            p += lua_list(fire(e, "OneKeyDruid"))
        p += lua_list(tick(4, 0.25))

        def main():
            return macro_attrs(lua).get("OneKeyDruidButton:macrotext", "")
        # the game decides by [swimming] when you press; the addon only sets it up
        want = ["/cast [swimming,noharm,noform:2][swimming,dead,noform:2] Aquatic Form", "/stopmacro [swimming,noharm][swimming,dead]",
                "/cast [noswimming,form:2] Cat Form", "/stopmacro [noswimming,form:2]"]
        if main().split("\n")[:4] != want:
            p.append("out of combat F does not start with the water lines: %r" % main()[:160])
        # in water the label says so (where the client tells)
        lua.execute("STUB.swimming = true")
        p += lua_list(tick(2, 0.25))
        if "Aquatic Form" not in (ns.DruidHud() or ""):
            p.append("in water the HUD says %r" % ns.DruidHud())
        if main().split("\n")[:2] != want[:2]:
            p.append("in water F holds %r" % main())
        # a secret or missing swim state: the macro still works
        lua.execute("STUB.swimming = STUB_secret()")
        p += lua_list(tick(2, 0.25))
        if main().split("\n")[:2] != want[:2]:
            p.append("with a secret swim state F holds %r" % main())
        # fighting in the water (owner, 24.11.): with a living enemy as the target
        # the HUD does not send you into Aquatic Form; with its corpse it does again
        lua.execute('STUB.swimming = true STUB.targetName = "Murloc" STUB.targetLevel = 20')
        p += lua_list(fire("PLAYER_TARGET_CHANGED"))
        p += lua_list(tick(2, 0.25))
        if "Aquatic Form" in (ns.DruidHud() or ""):
            p.append("an enemy as the target in the water and the HUD says %r" % ns.DruidHud())
        # in Aquatic Form with a living enemy: F is the fighting form first
        lua.execute("STUB.form = 2")
        p += lua_list(fire("UPDATE_SHAPESHIFT_FORM"))
        p += lua_list(tick(2, 0.25))
        if main().split("\n")[-1] != "/cast [form:2] Cat Form" or "Cat Form" not in (ns.DruidHud() or ""):
            p.append("Aquatic Form and an enemy: F holds %r, the HUD says %r" % (main()[-60:], ns.DruidHud()))
        if len(main()) > 255:
            p.append("the water macro is %d characters" % len(main()))
        lua.execute("STUB.form = 3")
        p += lua_list(fire("UPDATE_SHAPESHIFT_FORM"))
        # a secret answer about the target: the land logic, not a key that does nothing
        lua.execute("local ca = UnitCanAttack STUB.ca2 = ca UnitCanAttack = function(a, b) if b == 'target' then return STUB_secret() end return ca(a, b) end")
        p += lua_list(tick(2, 0.25))
        if main().strip() in ("", "\n".join(want[:2])) or "Aquatic Form" in (ns.DruidHud() or ""):
            p.append("a secret target answer in the water leaves F with %r (HUD %r)" % (main()[:80], ns.DruidHud()))
        lua.execute("UnitCanAttack = STUB.ca2")
        lua.execute("UnitIsDead = function(u) return u == 'target' end")
        p += lua_list(tick(2, 0.25))
        if "Aquatic Form" not in (ns.DruidHud() or ""):
            p.append("a corpse as the target in the water and the HUD says %r" % ns.DruidHud())
        lua.execute("UnitIsDead = function() return false end STUB.targetName = nil STUB.swimming = false")
        p += lua_list(fire("PLAYER_TARGET_CHANGED"))
        # in combat nothing changes
        lua.execute("STUB.swimming = true STUB.combat = true")
        p += lua_list(tick(2, 0.25))
        for v in lua_list(lua.eval("STUB.violations")):
            p.append("taint: " + v)
        return p

    @S.test("hunter: in melee the HUD says Ctrl+F; Ctrl+F is Wing Clip, Mongoose, Raptor; no error voice")
    def _():
        p = []
        probe, _ = load_addon(new_lua(), ["Classes.lua"])
        CL = probe.CLASSES["HUNTER"]
        spells = {v[1]: v[2] for v in CL.spells.values()}
        lua = new_lua()
        set_class(lua, "HUNTER", 3, 20, spells)
        lua.execute("STUB.buffs = {}")
        ns, errs = load_addon(lua)
        p += errs
        fire, tick, slash = lua.eval("STUB.fire"), lua.eval("STUB.tick"), lua.eval("STUB.slash")
        for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
            p += lua_list(fire(e, "OneKeyDruid"))
        p += lua_list(tick(4, 0.25))
        behind = ns.OneKeyMacros.behind or ""
        acts = [l for l in behind.split("\n") if l.startswith("/cast")]
        if len(acts) < 3 or "Wing Clip, null" not in acts[0] or "Raptor Strike" not in acts[-1]:
            p.append("Ctrl+F is %r" % behind)
        if lua.eval("STUB.cvars.Sound_EnableErrorSpeech") != "0":
            p.append("the spoken error stays on")
        lua.execute('STUB.targetName = "Venture Co. Operator" STUB.targetLevel = 20')
        p += lua_list(fire("PLAYER_TARGET_CHANGED"))
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        lua.execute('STUB.combat = true STUB.inRange = { ["Raptor Strike"] = false }')
        p += lua_list(tick(2, 0.25))
        if ns.OneKeyAlert():
            p.append("a melee hint at range: %r" % ns.OneKeyAlert())
        lua.execute('STUB.inRange = { ["Raptor Strike"] = true }')
        p += lua_list(tick(2, 0.25))
        if "Ctrl+F" not in (ns.OneKeyAlert() or ""):
            p.append("in melee the HUD says %r" % ns.OneKeyAlert())
        lua.execute("STUB.combat = false")
        p += lua_list(fire("PLAYER_REGEN_ENABLED"))
        e = slash("errorvoice on")
        if e:
            p.append(e)
        if lua.eval("STUB.cvars.Sound_EnableErrorSpeech") != "1":
            p.append("/okd errorvoice on did not bring the voice back")
        return p

    @S.test("logic: route and water advice")
    def _():
        lua = new_lua()
        ns, errs = load_addon(lua, ["Logic.lua"])
        L, p = ns.Logic, []
        adv = L.Route(18, "Darkshore")
        adv = adv[0] if isinstance(adv, tuple) else adv
        if not adv or "Darkshore" not in adv:
            p.append("no advice to leave Darkshore at 18: %r" % adv)
        r14 = L.Route(14, "Darkshore")
        if (r14[0] if isinstance(r14, tuple) else r14):
            p.append("advice to leave Darkshore at 14")
        if L.WaterFor(18) != "Ice Cold Milk":
            p.append("water for 18: " + str(L.WaterFor(18)))
        return p

    classes = [("DRUID", 11), ("MAGE", 8), ("WARRIOR", 1), ("ROGUE", 4), ("HUNTER", 3),
               ("PRIEST", 5), ("WARLOCK", 9), ("PALADIN", 2), ("SHAMAN", 7)]

    for cls, cid in classes:
        for level in ((5, 20, 32) if cls == "DRUID" else (20,)):
            @S.test("smoke: %s level %d — login, rest, fight, slash commands" % (cls.lower(), level))
            def _(cls=cls, cid=cid, level=level):
                lua = new_lua()
                if cls == "DRUID":
                    spells = druid_spells(level)
                else:
                    # every spell of the class list, so all its macro lines are built
                    probe, _ = load_addon(new_lua(), ["Classes.lua"])
                    spells = {}
                    for k, v in probe.CLASSES[cls].spells.items():
                        spells[v[1]] = v[2]
                set_class(lua, cls, cid, level, spells)
                lua.execute('STUB.buffs = {}')
                ns, errs = load_addon(lua)
                errs += run_session(lua)
                for v in lua_list(lua.eval("STUB.violations")):
                    errs.append("taint: " + v)
                for k, v in macro_attrs(lua).items():
                    if len(v) > MACRO_LIMIT:
                        errs.append("%s: %d chars" % (k, len(v)))
                e = lua.eval("STUB.slash")("bind F")
                if e:
                    errs.append("/okd bind F: " + e)
                b = lua.eval("STUB.bindings")
                if not b["F"]:
                    errs.append("no key bound to F after /okd bind F")
                if not b["G"]:
                    errs.append("emergency key G not bound")
                return errs

    for cls, cid in (("DRUID", 11), ("MAGE", 8)):
        @S.test("alarm: %s attacked while away hears a sound" % cls.lower())
        def _(cls=cls, cid=cid):
            lua = new_lua()
            spells = druid_spells(20) if cls == "DRUID" else \
                {v[1]: v[2] for v in load_addon(new_lua(), ["Classes.lua"])[0].CLASSES[cls].spells.values()}
            set_class(lua, cls, cid, 20, spells)
            lua.execute("STUB.buffs = {}")
            ns, errs = load_addon(lua)
            fire, tick = lua.eval("STUB.fire"), lua.eval("STUB.tick")
            for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
                errs += lua_list(fire(e, "OneKeyDruid"))
            errs += lua_list(tick(60, 10))          # ten minutes without a press
            errs += lua_list(fire("PLAYER_REGEN_DISABLED"))  # comes before the lock
            lua.execute("STUB.combat = true")
            errs += lua_list(tick(20, 0.5))
            if lua.eval("STUB.sounds") == 0:
                errs.append("no alarm sound in a fight after ten idle minutes")
            # still sounding a minute into the fight (22.11.: it stopped at 30 s)
            errs += lua_list(tick(60, 0.5))     # 40 s into the fight
            n = lua.eval("STUB.sounds")
            errs += lua_list(tick(40, 0.5))
            if lua.eval("STUB.sounds") <= n:
                errs.append("the alarm went quiet before the fight ended")
            return errs

    def mage_session(level, extra=(), drop=()):
        probe, _ = load_addon(new_lua(), ["Classes.lua"])
        CL = probe.CLASSES["MAGE"]
        allspells = {v[1]: (v[2], k) for k, v in CL.spells.items()}
        trained = {"fireball": 1, "frostarmor": 1, "frostbolt": 4, "ai": 6, "fireblast": 6, "water": 4, "food": 6,
                   "missiles": 8, "poly": 8, "nova": 10, "shoot": 1, "blink": 20, "cone": 26}
        for k in extra:
            trained[k] = 1
        for k in drop:
            trained.pop(k, None)
        spells = {sid: name for sid, (name, k) in allspells.items() if trained.get(k, 99) <= level}
        lua = new_lua()
        set_class(lua, "MAGE", 8, level, spells)
        lua.execute("STUB.buffs = {}")
        ns, errs = load_addon(lua)
        fire, tick = lua.eval("STUB.fire"), lua.eval("STUB.tick")
        for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
            errs += lua_list(fire(e, "OneKeyDruid"))
        errs += lua_list(tick(2, 0.25))
        return lua, ns, errs, fire, tick

    @S.test("interrupt: the target casts, the mage's HUD names Counterspell's key until the cast ends or it is cast")
    def _():
        lua, ns, p, fire, tick = mage_session(30, ("cs",))
        lua.execute('STUB.targetName = "Defias Wizard" STUB.targetLevel = 30')
        p += lua_list(fire("PLAYER_TARGET_CHANGED"))
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        lua.execute("STUB.combat = true")
        p += lua_list(tick(2, 0.25))
        if "Counterspell" in (ns.OneKeyAlert() or ""):
            p.append("no cast yet, the HUD says %r" % ns.OneKeyAlert())
        p += lua_list(fire("UNIT_SPELLCAST_START", "player", "x", 116))
        p += lua_list(tick(1, 0.25))
        if "Counterspell" in (ns.OneKeyAlert() or ""):
            p.append("the player's own cast counts as the target's: %r" % ns.OneKeyAlert())
        p += lua_list(fire("UNIT_SPELLCAST_START", "target", "x", 133))
        p += lua_list(tick(1, 0.25))
        t = ns.OneKeyAlert() or ""
        if "Counterspell" not in t or "Shift+G" not in t:
            p.append("the target casts, the HUD says %r" % t)
        p += lua_list(fire("UNIT_SPELLCAST_STOP", "target", "x", 133))
        p += lua_list(tick(1, 0.25))
        if "Counterspell" in (ns.OneKeyAlert() or ""):
            p.append("the cast ended, the hint stays: %r" % ns.OneKeyAlert())
        # a cast nobody stops ends by itself (no stop event seen)
        p += lua_list(fire("UNIT_SPELLCAST_START", "target", "x", 133))
        p += lua_list(tick(60, 0.25))
        if "Counterspell" in (ns.OneKeyAlert() or ""):
            p.append("15 s after a cast began the hint stays: %r" % ns.OneKeyAlert())
        # Counterspell cast: 30 s without the hint
        p += lua_list(lua.eval("STUB.castDone")(2139))
        p += lua_list(fire("UNIT_SPELLCAST_START", "target", "x", 133))
        p += lua_list(tick(1, 0.25))
        if "Counterspell" in (ns.OneKeyAlert() or ""):
            p.append("Counterspell on cooldown is named: %r" % ns.OneKeyAlert())
        p += lua_list(fire("UNIT_SPELLCAST_STOP", "target", "x", 133))
        p += lua_list(tick(140, 0.25))
        A = lambda: "Counterspell" in (ns.OneKeyAlert() or "")
        # what the client says about the cast, in plain values: its end ...
        lua.execute('STUB.targetCast = { "Fireball", (STUB.now + 2) * 1000, false }')
        p += lua_list(fire("UNIT_SPELLCAST_START", "target", "x", 133))
        p += lua_list(tick(4, 0.25))
        if not A():
            p.append("one second into a two second cast the hint is gone")
        p += lua_list(tick(8, 0.25))
        if A():
            p.append("the cast's own end has passed and the hint stays")
        # ... and that it cannot be interrupted: no key
        lua.execute('STUB.targetCast = { "Shielded Bolt", (STUB.now + 3) * 1000, true }')
        p += lua_list(fire("UNIT_SPELLCAST_START", "target", "x", 133))
        p += lua_list(tick(1, 0.25))
        if A():
            p.append("a cast that cannot be interrupted is named")
        lua.execute('STUB.targetCast = nil STUB.targetChannel = { "Shielded Drain", (STUB.now + 3) * 1000, true }')
        p += lua_list(fire("UNIT_SPELLCAST_CHANNEL_START", "target", "x", 133))
        p += lua_list(tick(1, 0.25))
        if A():
            p.append("a channel that cannot be interrupted is named")
        # secret answers: nothing is compared, the guess stands
        lua.execute('STUB.targetChannel = nil STUB.targetCast = { STUB_secret(), STUB_secret(), STUB_secret() }')
        p += lua_list(fire("UNIT_SPELLCAST_START", "target", "x", 133))
        p += lua_list(tick(1, 0.25))
        if not A():
            p.append("a cast with secret details is not named")
        p += lua_list(fire("UNIT_SPELLCAST_STOP", "target", "x", 133))
        # a channel says "succeeded" as it begins and goes on
        lua.execute('STUB.targetCast = nil STUB.targetChannel = { "Drain Life", (STUB.now + 5) * 1000, false }')
        p += lua_list(fire("UNIT_SPELLCAST_CHANNEL_START", "target", "x", 689))
        p += lua_list(fire("UNIT_SPELLCAST_SUCCEEDED", "target", "x", 689))
        p += lua_list(tick(1, 0.25))
        if not A():
            p.append("a channel loses its hint at its own start")
        p += lua_list(fire("UNIT_SPELLCAST_CHANNEL_STOP", "target", "x", 689))
        # a new target in the middle of a cast
        lua.execute('STUB.targetChannel = nil STUB.targetCast = { "Fireball", (STUB.now + 2) * 1000, false }')
        p += lua_list(fire("PLAYER_TARGET_CHANGED"))
        p += lua_list(tick(1, 0.25))
        if not A():
            p.append("a target picked in the middle of its cast is not named")
        lua.execute('STUB.targetCast = nil')
        p += lua_list(fire("PLAYER_TARGET_CHANGED"))
        p += lua_list(tick(1, 0.25))
        if A():
            p.append("a new target that is not casting is named")
        e = lua.eval("STUB.slash")("interrupt off")
        if e:
            p.append("/okd interrupt off: %s" % e)
        p += lua_list(tick(140, 0.25))
        p += lua_list(fire("UNIT_SPELLCAST_START", "target", "x", 133))
        p += lua_list(tick(1, 0.25))
        if "Counterspell" in (ns.OneKeyAlert() or ""):
            p.append("/okd interrupt off, the hint shows: %r" % ns.OneKeyAlert())
        return p

    @S.test("interrupt: the target casts, the druid is told Shift+F (as a cat twice: the bear, then Bash); not for a minute after Bash")
    def _():
        p = []
        lua = new_lua()
        set_class(lua, "DRUID", 11, 30, druid_spells(30))
        lua.execute("STUB.buffs = {} STUB.form = 1")
        ns, errs = load_addon(lua)
        p += errs
        fire, tick = lua.eval("STUB.fire"), lua.eval("STUB.tick")
        for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
            p += lua_list(fire(e, "OneKeyDruid"))
        p += lua_list(tick(4, 0.25))
        lua.execute('STUB.targetName = "Nightbane Shadow Weaver" STUB.targetLevel = 28')
        p += lua_list(fire("PLAYER_TARGET_CHANGED"))
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        lua.execute("STUB.combat = true")
        p += lua_list(tick(2, 0.25))
        if "Bash" in (ns.DruidAlert() or ""):
            p.append("no cast yet, the big text says %r" % ns.DruidAlert())
        p += lua_list(fire("UNIT_SPELLCAST_START", "target", "x", 695))
        p += lua_list(tick(1, 0.25))
        t = ns.DruidAlert() or ""
        if "Bash" not in t or "Shift+" not in t:
            p.append("a bear, the target casts, the big text says %r" % t)
        p += lua_list(fire("UNIT_SPELLCAST_INTERRUPTED", "target", "x", 695))
        p += lua_list(tick(1, 0.25))
        if "Bash" in (ns.DruidAlert() or ""):
            p.append("the cast was stopped, the text stays: %r" % ns.DruidAlert())
        # as a cat against a mob: nothing (0.49.2, REQ-96; tried again in
        # 0.61.0 for a day: shown 58 times, no Bash)
        lua.execute("STUB.form = 3")
        p += lua_list(fire("UPDATE_SHAPESHIFT_FORM"))
        p += lua_list(fire("UNIT_SPELLCAST_CHANNEL_START", "target", "x", 695))
        p += lua_list(tick(1, 0.25))
        if "Bash" in (ns.DruidAlert() or ""):
            p.append("a cat is told to Bash a mob's cast: %r" % ns.DruidAlert())
        # as a cat against a player: the same key, twice (the bear, then Bash)
        lua.execute("STUB.targetIsPlayer = true")
        p += lua_list(tick(1, 0.25))
        h = ns.DruidAlert() or ""
        lua.execute("STUB.targetIsPlayer = false")
        if "Bash" not in h or "Shift+" not in h or "twice" not in h:
            p.append("a cat, the target casts, the big text says %r" % h)
        # a secret answer from UnitIsPlayer: no error, no hint for the cat
        lua.execute('STUB.targetIsPlayer = "secret"')
        p += lua_list(tick(1, 0.25))
        if "Bash" in (ns.DruidAlert() or ""):
            p.append("UnitIsPlayer secret, a cat is still told to Bash: %r" % ns.DruidAlert())
        lua.execute("STUB.targetIsPlayer = false")
        # the keys themselves (0.58.0): Shift in a fight is the bear first, then Bash; Alt has Roots only out of a fight
        sh = macro_attrs(lua).get("OneKeyDruidHeal:macrotext", "")
        cc = macro_attrs(lua).get("OneKeyDruidStop:macrotext", "")
        if "/cast [combat,noform:1] Bear Form; [combat,harm,nodead] Bash" not in sh:
            p.append("Shift+F in a fight is not the bear and then Bash: %r" % sh)
        if "[nocombat,harm,nodead] Entangling Roots" not in cc or len(cc) > 255:
            p.append("Alt+F out of a fight has no Roots, or is too long: %r" % cc)
        p += lua_list(fire("UNIT_SPELLCAST_CHANNEL_STOP", "target", "x", 695))
        # Bash used: silent for its minute
        lua.execute("STUB.form = 1")
        p += lua_list(fire("UPDATE_SHAPESHIFT_FORM"))
        p += lua_list(lua.eval("STUB.castDone")(5211))
        p += lua_list(fire("UNIT_SPELLCAST_START", "target", "x", 695))
        p += lua_list(tick(1, 0.25))
        if "Bash" in (ns.DruidAlert() or ""):
            p.append("Bash on cooldown is named: %r" % ns.DruidAlert())
        return p

    def druid_at(level, setup):
        lua = new_lua()
        set_class(lua, "DRUID", 11, level, druid_spells(level))
        lua.execute('STUB.buffs = { ["Mark of the Wild"] = true, ["Thorns"] = true } STUB.inRange = {} ' + setup)
        ns, errs = load_addon(lua)
        fire, tick = lua.eval("STUB.fire"), lua.eval("STUB.tick")
        for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
            errs += lua_list(fire(e, "OneKeyDruid"))
        errs += lua_list(fire("PLAYER_TARGET_CHANGED")) + lua_list(tick(4, 0.25))
        return lua, ns, errs, fire, tick

    MOB = 'STUB.targetName = "Wolf" STUB.targetLevel = 40 STUB.targetClass = "normal" '

    @S.test("druid: in Prowl F is Pounce alone and then the chain; it stays for the fight's start; before level 36 and out of Prowl the old macro")
    def _():
        p = []
        lua = new_lua()
        nsl, _ = load_addon(lua, ["Logic.lua"])
        for lvl in (30, 36, 60):
            o = druid_macros(lua, nsl, lvl, "cat")
            f = o.fightProwl or ""
            if lvl < 36:
                if f:
                    p.append("a chain from Prowl without Pounce: %r" % f)
                continue
            if "[form:3,stealth] Pounce" not in f or "[form:3,nostealth] reset=target Rake, Claw" not in f or "Faerie Fire" in f or len(f) > 255:
                p.append("level %d: the chain from Prowl is wrong: %r" % (lvl, f))
        if druid_macros(lua, nsl, 40, "bear").fightProwl:
            p.append("a bear plan has a Prowl chain")
        lua, ns, errs, fire, tick = druid_at(40, MOB + "STUB.form = 3")
        p += errs
        key = lambda: macro_attrs(lua).get("OneKeyDruidButton:macrotext", "")
        if "Pounce" in key() and "nostealth" in key():
            p.append("out of Prowl the Prowl chain is on F: %r" % key())
        lua.execute('STUB.buffs["Prowl"] = true STUB.stealthed = true')
        p += lua_list(fire("UNIT_AURA", "player")) + lua_list(tick(2, 0.25))
        if "[form:3,stealth] Pounce" not in key():
            p.append("in Prowl F is not Pounce: %r" % key())
        big = ns.DruidAlert() or ""
        if "Pounce" not in big or "Ctrl+F" not in big:
            p.append("in Prowl the big text does not name both openers: %r" % big)
        # Pounce broke the stealth, the fight begins
        lua.execute('STUB.buffs["Prowl"] = nil STUB.stealthed = false')
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        if "[form:3,stealth] Pounce" not in key():
            p.append("the chain is swapped as the fight starts: %r" % key())
        lua.execute("STUB.combat = true")
        p += lua_list(lua.eval("STUB.castDone")(9005)) + lua_list(tick(1, 0.25))
        h = ns.DruidAlert() or ""
        if "BEHIND" not in h or "Shred" not in h:
            p.append("after Pounce on a mob the key behind is not named: %r" % h)
        return p

    @S.test("druid: against a mob five levels under, the Bite stands where Rip did, from Prowl too; not nearer, not a player or an elite")
    def _():
        p = []
        lua, ns, errs, fire, tick = druid_at(40, 'STUB.targetName = "Wolf" STUB.targetClass = "normal" STUB.targetLevel = 35 STUB.form = 3')
        p += errs
        key = lambda: macro_attrs(lua).get("OneKeyDruidButton:macrotext", "")
        def at(setup):
            lua.execute(setup)
            p.extend(lua_list(fire("PLAYER_TARGET_CHANGED")) + lua_list(tick(4, 0.25)))
            seq = [l for l in key().split("\n") if l.startswith("/castsequence") and "Claw" in l]
            return seq[0] if len(seq) == 1 else key()
        def weak(s):
            return "Rip" not in s and s.endswith(", Ferocious Bite") and s.count("Ferocious Bite") == 1
        s = at("STUB.targetLevel = 35")
        if not weak(s):
            p.append("five under: %r" % s)
        for why, setup in (("four under", "STUB.targetLevel = 36"), ("a player", "STUB.targetLevel = 30 STUB.targetIsPlayer = true"),
                           ("an elite", 'STUB.targetIsPlayer = false STUB.targetClass = "elite"')):
            s = at(setup)
            if "Rip" not in s:
                p.append("%s gets the weak mob's chain: %r" % (why, s))
        lua.execute('STUB.buffs["Prowl"] = true STUB.stealthed = true')
        p += lua_list(fire("UNIT_AURA", "player"))
        s = at('STUB.targetClass = "normal" STUB.targetLevel = 30')
        if not weak(s) or "stealth] Pounce" not in key():
            p.append("from Prowl: %r" % key())
        # the fight line tells the two Prowl chains apart
        for setup, letter in (("", "q"), ("STUB.targetLevel = 39", "o")):
            at('STUB.inCombat = false ' + setup)
            p.extend(lua_list(fire("PLAYER_REGEN_DISABLED")))
            cplus = [l for l in lua_list(lua.eval("OneKeyDruidDB.lines")) if "|C+|" in l]
            if not cplus or not cplus[-1].endswith("|cat|" + letter):
                p.append("the fight line wants %s: %r" % (letter, cplus[-1:]))
            p.extend(lua_list(fire("PLAYER_REGEN_ENABLED")))
        at('STUB.inCombat = false STUB.targetLevel = 35 STUB.targetClass = "elite"')
        if "Pounce" in key() or "Faerie Fire" not in key():
            p.append("an elite from Prowl loses its loop: %r" % key())
        return p

    @S.test("druid: the emergency key carries Frenzied Regeneration with Enrage when ready, without the cooling Grasp line, and the screen names it under heavy hits")
    def _():
        p = []
        lua = new_lua()
        nsl, _ = load_addon(lua, ["Logic.lua"])
        N = lua.eval('{frenzy="Frenzied Regeneration", enrage="Enrage"}')
        base = "/use [combat] item:118\n/cast [noform] Bear Form"
        t, added = nsl.Logic.AddFrenzy(base, 1, N, True)
        want = ("/castsequence [combat] reset=combat item:118, null\n/cast [noform] Bear Form\n"
                "/cast [form:1] Frenzied Regeneration\n/cast [form:1] Enrage")
        if not added or t != want:
            p.append("with Enrage: %r" % t)
        t, added = nsl.Logic.AddFrenzy(base, 1, N, False)
        if "Enrage" in t or not t.endswith("\n/cast [form:1] Frenzied Regeneration"):
            p.append("Enrage cooling: %r" % t)
        t, added = nsl.Logic.AddFrenzy("x" * 200, 1, N, True)
        if not added or "Enrage" in t or len(t) > 255:
            p.append("room for the heal alone: %r" % t)
        t, added = nsl.Logic.AddFrenzy("x" * 240, 1, N, True)
        if added or t != "x" * 240:
            p.append("no room, yet changed: %r" % t)
        lua, ns, errs, fire, tick = druid_at(40, MOB + "STUB.form = 1")
        p += errs
        g = lambda: macro_attrs(lua).get("OneKeyDruidSOS:macrotext", "")
        def start():
            q = lua_list(fire("PLAYER_REGEN_DISABLED"))
            lua.execute("STUB.combat = true")
            return q + lua_list(tick(2, 0.25))
        def stop():
            lua.execute("STUB.combat = false")
            return lua_list(fire("PLAYER_REGEN_ENABLED")) + lua_list(tick(2, 0.25))
        p += start()
        text = g()
        if not text.endswith("\n/cast [form:1] Frenzied Regeneration\n/cast [form:1] Enrage") or len(text) > 255:
            p.append("G in the fight: %r" % text)
        for _ in range(10):
            p += lua_list(fire("UNIT_COMBAT", "player", "WOUND", "", 10, 1))
        p += lua_list(tick(2, 0.25))
        h = ns.DruidAlert() or ""
        if "Frenzied Regeneration" not in h or " G " not in h:
            p.append("heavy hits, the screen says %r" % h)
        p += lua_list(lua.eval("STUB.castDone")(22842)) + lua_list(tick(2, 0.25))
        if "Frenzied" in (ns.DruidAlert() or ""):
            p.append("used, still named: %r" % ns.DruidAlert())
        p += stop()
        # cooling: not on the key, and no Enrage for nothing
        lua.execute('STUB.cds = { ["Frenzied Regeneration"] = { start = STUB.now, dur = 180 } }')
        p += start()
        if "Frenzied" in g() or "Enrage" in g():
            p.append("on its cooldown it is on G: %r" % g())
        p += stop()
        p += stop()
        lua.execute('STUB.cds = {} OneKeyDruidDB.graspfirst = false')
        p += lua_list(tick(800, 0.25))
        p += start()
        if "Frenzied" in g() or "Nature's Grasp" not in g().split("\n")[-1]:
            p.append("Grasp ready and kept last, the heal would block it: %r" % g())
        p += stop()
        lua.execute("OneKeyDruidDB.frenzy = false OneKeyDruidDB.graspfirst = true")
        p += lua_list(tick(800, 0.25))
        p += start()
        if "Frenzied" in g():
            p.append("frenzy off, yet on G: %r" % g())
        return p

    @S.test("druid: many hits from a mob with Bash ready names the stun and then the heal; none while Pounce holds or with a player")
    def _():
        p = []
        lua, ns, errs, fire, tick = druid_at(40, MOB + "STUB.form = 1")
        p += errs
        lua.execute("OneKeyDruidDB.frenzy = false")
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        lua.execute("STUB.combat = true")
        for _ in range(20):
            p += lua_list(fire("UNIT_COMBAT", "player", "WOUND", "", 10, 1))
        p += lua_list(tick(2, 0.25))
        h = ns.DruidAlert() or ""
        if "MANY HITS" not in h or "Shift+F" not in h or "Alt+F" not in h:
            p.append("bear under many hits: %r" % h)
        lua.execute("STUB.form = 3")
        p += lua_list(fire("UPDATE_SHAPESHIFT_FORM")) + lua_list(tick(2, 0.25))
        h = ns.DruidAlert() or ""
        if "Shift+F twice" not in h:
            p.append("cat under many hits: %r" % h)
        p += lua_list(lua.eval("STUB.castDone")(9005)) + lua_list(tick(11, 0.25))
        # past the 2.5 s of "behind him", still inside the stun
        for _ in range(20):
            p += lua_list(fire("UNIT_COMBAT", "player", "WOUND", "", 10, 1))
        p += lua_list(tick(1, 0.01))
        if "MANY HITS" in (ns.DruidAlert() or ""):
            p.append("Bash named while Pounce holds: %r" % ns.DruidAlert())
        p += lua_list(tick(16, 0.25))
        lua.execute('STUB.targetIsPlayer = "secret"')
        p += lua_list(tick(1, 0.25))
        if "MANY HITS" not in (ns.DruidAlert() or ""):
            p.append("UnitIsPlayer secret counted as a player: %r" % ns.DruidAlert())
        lua.execute("STUB.targetIsPlayer = true")
        p += lua_list(tick(1, 0.25))
        if "MANY HITS" in (ns.DruidAlert() or ""):
            p.append("the mob text against a player: %r" % ns.DruidAlert())
        return p

    @S.test("druid: the heal hint asks for two presses while Grasp is first, MANY HITS needs the bear's mana, an elite's hold says elite")
    def _():
        p = []
        lua, ns, errs, fire, tick = druid_at(40, MOB + "STUB.form = 1")
        p += errs
        def hits(n):
            for _ in range(n):
                p.extend(lua_list(fire("UNIT_COMBAT", "player", "WOUND", "", 10, 1)))
            p.extend(lua_list(tick(2, 0.25)))
            return ns.DruidAlert() or ""
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        lua.execute("STUB.combat = true")
        h = hits(10)
        if "TWICE" not in h or "Frenzied Regeneration" not in h:
            p.append("Grasp first and uncast: %r" % h)
        p += lua_list(lua.eval("STUB.castDone")(16689))
        h = hits(1)
        if "Frenzied Regeneration" not in h or "TWICE" in h:
            p.append("after Grasp one press is enough: %r" % h)
        lua.execute('OneKeyDruidDB.frenzy = false STUB.form = 3 STUB.usable = { ["Bear Form"] = false, ["Dire Bear Form"] = false }')
        p += lua_list(fire("UPDATE_SHAPESHIFT_FORM"))
        h = hits(20)
        if "MANY HITS" in h:
            p.append("no mana for the bear, yet: %r" % h)
        why = ns.Logic.HoldWhy
        got = [why(-2, "elite"), why(0, "rareelite"), why(4, "elite"), why(3, "normal"), why(1, "worldboss"), why(99, "elite")]
        if got != ["elite -2", "elite +0", "elite +4", "+3", "boss +1", "??"]:
            p.append("hold reasons: %r" % got)
        return p

    @S.test("druid: the heal hint is heard once a fight and not with sound off; Ctrl+G leaves Prowl on a second press")
    def _():
        p = []
        for sound in (True, False):
            lua, ns, errs, fire, tick = druid_at(40, MOB + "STUB.form = 1")
            p += errs
            lua.execute("OneKeyDruidDB.alarm = false OneKeyDruidDB.sound = %s" % ("true" if sound else "false"))
            p += lua_list(fire("PLAYER_REGEN_DISABLED"))
            lua.execute("STUB.combat = true STUB.sounds = 0")
            for _ in range(10):
                p += lua_list(fire("UNIT_COMBAT", "player", "WOUND", "", 10, 1))
            p += lua_list(tick(12, 0.25))
            if "Frenzied Regeneration" not in (ns.DruidAlert() or ""):
                p.append("sound %s: no hint: %r" % (sound, ns.DruidAlert()))
            if lua.eval("STUB.sounds") != (1 if sound else 0):
                p.append("sound %s: heard %d times" % (sound, lua.eval("STUB.sounds")))
        lua = new_lua()
        nsl, _ = load_addon(lua, ["Logic.lua"])
        h = druid_macros(lua, nsl, 15, "cat").hide or ""
        if "Shadowmeld" not in h:
            p.append("Shadowmeld is not the night elf's key: %r" % h)
        o = druid_macros(lua, nsl, 40, "cat", drop=("shadowmeld",))
        lines = str(o.hide or "").split("\n")
        if not any(l.startswith("/cancelaura [") and l.endswith("stealth] Prowl") for l in lines):
            p.append("no way out of Prowl: %r" % lines)
        long = lua.eval("""{bear="Baerengestalt",cat="Verwandlung: Katze",prowl="Raubtierschleichen",
            charge="Wilde Attacke: Katzengestalt",chargeBear="Wilde Attacke"}""")
        kn = lua.eval("{bear=true,cat=true,prowl=true,charge=true,chargeBear=true}")
        cfg = lua.eval("{}")
        for k in nsl.Logic.DEFAULTS.keys():
            cfg[k] = nsl.Logic.DEFAULTS[k]
        o = nsl.Logic.BuildMacros(kn, long, lua.eval("{B=1,A=2,C=3}"), "cat", cfg, lua.eval("{}"))
        if not o.hideLeap or len(str(o.hide)) > 255:
            p.append("long names: %d chars, leap %r" % (len(str(o.hide)), o.hideLeap))
        lua, ns, errs, fire, tick = druid_at(40, "STUB.form = 3")
        p += errs
        lua.execute('OneKeyDruidDB.quests = false STUB.buffs = { Prowl = true, ["Mark of the Wild"] = true, Thorns = true }')
        lua.execute('STUB.click("OneKeyDruidButton", true)')
        p += lua_list(tick(400, 0.25))
        away = lambda: [x for x in lua_list(lua.eval("STUB.shown")) if "Going AFK" in str(x)]
        if away():
            p.append("asked to press Ctrl while hidden: %r" % away()[-1])
        lua.execute('STUB.buffs = { ["Mark of the Wild"] = true, Thorns = true }')
        p += lua_list(tick(20, 0.25))
        if not away():
            p.append("no away hint out of stealth")
        return p

    @S.test("log: warnings and the AFK alarm are written (W), the meter's damage by spell after a fight (Y), a finisher's combo points")
    def _():
        p = []
        lua = new_lua()
        set_class(lua, "DRUID", 11, 30, druid_spells(30))
        lua.execute("STUB.buffs = {} STUB.form = 3")
        ns, errs = load_addon(lua)
        p += errs
        fire, tick = lua.eval("STUB.fire"), lua.eval("STUB.tick")
        for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
            p += lua_list(fire(e, "OneKeyDruid"))
        lines = lambda: [str(l) for l in lua_list(lua.eval("OneKeyDruidDB.lines"))]
        code = lambda c: [l.split("|") for l in lines() if l.split("|")[1] == c]
        # away from the keys for a minute, then something attacks: the alarm, in the log
        p += lua_list(tick(240, 0.25))
        lua.execute('STUB.targetName = "Nightbane Shadow Weaver" STUB.targetLevel = 30')
        p += lua_list(fire("PLAYER_TARGET_CHANGED"))
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        lua.execute("STUB.combat = true")
        p += lua_list(tick(2, 0.25))
        if not [w for w in code("W") if w[2] == "afk alarm"]:
            p.append("no AFK alarm in the log: %r" % code("W"))
        # the target casts: the warning is in the log once, as plain text
        # (a cat is told only against a player, 0.49.2)
        lua.execute("STUB.targetIsPlayer = true")
        p += lua_list(fire("UNIT_SPELLCAST_START", "target", "x", 695))
        p += lua_list(tick(3, 0.25))
        lua.execute("STUB.targetIsPlayer = false")
        cast = [w for w in code("W") if "Bash" in "|".join(w[2:])]
        if len(cast) != 1:
            p.append("the cast warning is in the log %d times: %r" % (len(cast), code("W")))
        elif "|c" in "|".join(cast[0]) or len(cast[0]) != 3:
            p.append("the warning keeps its colour codes or has a '|' in it: %r" % cast[0])
        p += lua_list(fire("UNIT_SPELLCAST_STOP", "target", "x", 695))
        # five combo points, then Rip: the cast line carries the 5
        lua.execute("STUB.combo = 5")
        p += lua_list(fire("UNIT_POWER_UPDATE", "player", "COMBO_POINTS"))
        lua.execute("STUB.combo = 0")
        p += lua_list(fire("UNIT_POWER_UPDATE", "player", "COMBO_POINTS"))
        p += lua_list(lua.eval("STUB.castDone")(1079))
        rip = [a for a in code("A") if a[2] == "Rip"]
        if not rip or rip[-1][3:] != ["5"]:
            p.append("Rip is not logged with its five combo points: %r" % rip)
        p += lua_list(lua.eval("STUB.castDone")(1082))
        claw = [a for a in code("A") if a[2] == "Claw"]
        if not claw or len(claw[-1]) != 3:
            p.append("Claw (no finisher) carries a combo point field: %r" % claw)
        if code("Y"):
            p.append("damage by spell is written in the fight, when it is secret: %r" % code("Y"))
        # the fight ends: the meter's spells, strongest first
        lua.execute("STUB.combat = false")
        p += lua_list(fire("PLAYER_REGEN_ENABLED"))
        p += lua_list(tick(10, 0.25))
        y = code("Y")
        names = lambda r: [f.split("=")[0] for f in r[2:]]
        if len(y) != 1 or names(y[0])[:2] != ["Claw", "Rip"] or "Claw=812" not in y[0]:
            p.append("after the fight the damage by spell is %r" % y)
        # a client with no such call: nothing written, no error
        lua.execute("STUB.noMeterSpells = true")
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        lua.execute("STUB.combat = true")
        p += lua_list(tick(1, 0.25))
        lua.execute("STUB.combat = false")
        p += lua_list(fire("PLAYER_REGEN_ENABLED"))
        p += lua_list(tick(10, 0.25))
        if len(code("Y")) != 1:
            p.append("with no meter spells a Y line is written: %r" % code("Y"))
        lua.execute("STUB.noMeterSpells = false")
        # secret combo points in a fight: no error, and no count on the finisher
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        lua.execute("STUB.combat = true STUB.combo = STUB_secret()")
        p += lua_list(fire("UNIT_POWER_UPDATE", "player", "COMBO_POINTS"))
        p += lua_list(lua.eval("STUB.castDone")(1079))
        rip = [a for a in code("A") if a[2] == "Rip"]
        if len(rip[-1]) != 3:
            p.append("secret combo points gave the finisher a count: %r" % rip[-1])
        # the probe in a fight: the meter's spells are unreadable, and it says so
        e = lua.eval("STUB.slash")("probe")
        if e:
            p.append("/okd probe in a fight: %s" % e)
        probe = [str(l) for l in lua_list(lua.eval("OneKeyDruidDB.probes[#OneKeyDruidDB.probes]"))]
        spells = [l for l in probe if l.startswith("meter by spell:")]
        if not spells or "SECRET" not in spells[0]:
            p.append("the probe in a fight does not say the meter's spells are secret: %r" % spells)
        # the fight ends but the lock is still on when the timer comes: nothing read
        lua.execute("STUB.combo = 0")
        p += lua_list(fire("PLAYER_REGEN_ENABLED"))
        p += lua_list(tick(10, 0.25))
        if len(code("Y")) != 1:
            p.append("the meter was read while still locked: %r" % code("Y"))
        lua.execute("STUB.combat = false")
        # the meter's copy of your GUID is secret: your own GUID is used instead
        lua.execute("STUB.secretGuid = true")
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        lua.execute("STUB.combat = true")
        p += lua_list(tick(1, 0.25))
        lua.execute("STUB.combat = false")
        p += lua_list(fire("PLAYER_REGEN_ENABLED"))
        p += lua_list(tick(10, 0.25))
        if len(code("Y")) != 2:
            p.append("with a secret source GUID no damage by spell: %r" % code("Y"))
        e = lua.eval("STUB.slash")("probe")
        if e:
            p.append("/okd probe: %s" % e)
        probe = [str(l) for l in lua_list(lua.eval("OneKeyDruidDB.probes[#OneKeyDruidDB.probes]"))]
        if not any(l.startswith("percent: health") for l in probe) or not any(l.startswith("meter by spell: Claw=812") for l in probe):
            p.append("the probe has no percent or meter-by-spell line: %r" % probe)
        return p

    @S.test("macro: mage F is Frostbolt with up to two Fireballs before it, one macro per count; no cooldown on F")
    def _():
        p = []
        for level in (1, 4, 6, 10, 14, 15, 20, 26, 40):
            lua, ns, errs, fire, tick = mage_session(level, ("icelance",) if level >= 20 else ())
            p += errs
            M = ns.OneKeyMacros
            fight, heal, behind = M.fight or "", M.heal or "", M.behind or ""
            casts = [l for l in fight.split("\n") if l.startswith("/cast")]
            by = ns.OneKeyFightBy()
            if level < 4:
                if not casts or "Fireball" not in casts[0]:
                    p.append("level %d: Fireball is not the filler before Frostbolt: %r" % (level, casts[:1]))
            else:
                # the macro with no opener (attacked first): Frostbolt from the first press
                if "Fireball" in fight or not casts or "Frostbolt" not in casts[0]:
                    p.append("level %d: the plain fight macro is not Frostbolt first: %r" % (level, fight))
                # and one each for one and two Fireballs, once per target, then only
                # Frostbolt: the slow never lapses
                for n, want in ((1, "reset=target Fireball, null"), (2, "reset=target Fireball, Fireball, null")):
                    t = str(by[n] or "")
                    lines = [l for l in t.split("\n") if l.startswith("/cast")]
                    if want not in t or len(lines) < 2 or "Frostbolt" not in lines[1] or any("Fireball" in l for l in lines[1:]):
                        p.append("level %d: the macro for %d Fireball(s) is wrong: %r" % (level, n, t))
                    if len(t) > MACRO_LIMIT:
                        p.append("level %d: %d openers: %d chars" % (level, n, len(t)))
            for cd in ("Fire Blast", "Frost Nova", "Cone of Cold", "Ice Lance", "Ice Barrier"):
                if cd in fight:
                    p.append("level %d: %s (a cooldown) is on F and can stop the macro" % (level, cd))
            if level >= 20 and heal != "/castsequence [harm,nodead] reset=6/combat Frostbolt, Ice Lance":
                p.append("level %d: Shift+F is not Frostbolt, then Ice Lance, starting over after 6 s: %r" % (level, heal))
            # Frost Nova and Blink are on G only: a spell another key had put
            # on cooldown would hold G's sequence
            sos, others = M.sos or "", "\n".join([fight, heal, behind, M.cc or "", M.free or "", M.hide or ""])
            if "Frost Nova" in others or "Blink" in others:
                p.append("level %d: Frost Nova or Blink is on a key besides G" % level)
            want = [n for n, l in (("Frost Nova", 10), ("Blink", 20)) if level >= l]
            # reset by time only: the end of a fight must not put the sequence
            # back on Frost Nova while its cooldown still runs
            if want and not (sos.startswith("/stopcasting [combat]\n/castsequence reset=25 " + ", ".join(want)) and sos.split("\n")[1].endswith(", null")):
                p.append("level %d: G is not %s once through, starting over after 25 s: %r" % (level, ", ".join(want), sos))
            if level >= 6 and "Fire Blast" not in behind:
                p.append("level %d: Ctrl+F has no Fire Blast: %r" % (level, behind))
            if "!Shoot" not in fight:
                p.append("level %d: no wand fallback on F" % level)
            for k in ("fight", "heal", "behind", "hide"):
                if len(M[k] or "") > MACRO_LIMIT:
                    p.append("level %d %s: %d chars" % (level, k, len(M[k])))
        return p

    @S.test("mage: a fire mage (Pyroblast learned) slows once, then fills with Scorch and four Fireballs; PvP keeps Frostbolt")
    def _():
        p = []
        for level, extra in ((24, ("pyroblast", "scorch")), (40, ("pyroblast", "scorch", "icelance")), (60, ("pyroblast", "scorch"))):
            lua, ns, errs, fire, tick = mage_session(level, extra)
            p += errs
            M = ns.OneKeyMacros
            by = ns.OneKeyFightBy()
            for n in range(0, 3):
                t = str(by[n] or "")
                if not t:
                    continue
                lines = [l for l in t.split("\n") if l.startswith("/cast")]
                loop = [l for l in lines if l.endswith("reset=target Scorch, Fireball, Fireball, Fireball, Fireball")]
                slow = [i for i, l in enumerate(lines) if l.endswith("reset=target Frostbolt, null")]
                if len(loop) != 1 or len(slow) != 1 or t.count("Frostbolt") != 1 or slow[0] > lines.index(loop[0]) or len(t) > MACRO_LIMIT:
                    p.append("level %d, %d openers: the fire macro is %r" % (level, n, t))
                if n and "Fireball, null" not in lines[0]:
                    p.append("level %d: the opener is not before the loop: %r" % (level, t))
            if "Pyroblast" in M.fight:
                p.append("level %d: Pyroblast (6 s without Heating Up) is on F" % level)
            if "Frostbolt" not in (M.pvp or ""):
                p.append("level %d: the PvP chain lost the slow: %r" % (level, M.pvp))
        # a frost mage keeps Frostbolt, and Scorch alone does not make fire
        lua, ns, errs, fire, tick = mage_session(40, ("icelance", "scorch"))
        p += errs
        if "Scorch" in ns.OneKeyMacros.fight or "Frostbolt" not in ns.OneKeyMacros.fight:
            p.append("a frost mage lost Frostbolt: %r" % ns.OneKeyMacros.fight)
        return p

    @S.test("sim: the level 60 mage simulator ranks the Scorch loop far over Frostbolt for fire")
    def _():
        import importlib.util
        spec = importlib.util.spec_from_file_location("mage", os.path.join(ROOT, "tools", "sim", "mage.py"))
        Ms = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(Ms)
        P = dict(Ms.PARAMS)
        opt = Ms.run("fire", lambda: Ms.FireOptimal(), P, 80, 2)[0]
        loop = Ms.run("fire", lambda: Ms.Seq(["Scorch"] + ["Fireball"] * 4), P, 80, 2)[0]
        bolt = Ms.run("fire", lambda: Ms.Seq(["Frostbolt"]), P, 80, 2)[0]
        frost = Ms.run("frost", lambda: Ms.Seq(["Frostbolt"]), P, 80, 2)[0]
        fopt = Ms.run("frost", lambda: Ms.FrostOptimal(), P, 80, 2)[0]
        p = []
        if not (bolt < 0.7 * opt and 0.88 * opt < loop <= opt):
            p.append("fire: Frostbolt %.0f, loop %.0f, best %.0f" % (bolt, loop, opt))
        if not (0.85 * fopt < frost <= fopt):
            p.append("frost: Frostbolt %.0f, best %.0f" % (frost, fopt))
        return p

    @S.test("mage: Ice Barrier before the pull, once; a press that fails does not hold the key")
    def _():
        p = []
        lua, ns, errs, fire, tick = mage_session(40, ("icelance", "barrier", "icearmor", "magearmor"), drop=("water", "food"))
        p += errs
        lua.execute('STUB.buffs = { ["Arcane Intellect"] = true, ["Ice Armor"] = true }')
        lua.execute('STUB.cooldown["Ice Barrier"] = 30')
        lua.execute('STUB.targetName = "Dustwind Harpy" STUB.targetLevel = 40')
        main = lambda: macro_attrs(lua).get("OneKeyMain:macrotext", "")
        # Ice Armor is the armour kept up, not Mage Armor
        p += lua_list(tick(4, 0.25))
        if "Mage Armor" in main():
            p.append("F asks for Mage Armor with Ice Armor up: %r" % main())
        if main() != "/cast [@player] Ice Barrier":
            p.append("with an enemy picked and no barrier, F is not Ice Barrier: %r" % main())
        if (ns.OneKeyMacros.hide or "") != "/cast Ice Barrier":
            p.append("Ctrl+G is not Ice Barrier: %r" % ns.OneKeyMacros.hide)
        # the cast goes through: the buff is up, the key attacks
        p += lua_list(lua.eval("STUB.click")("OneKeyMain", True))
        lua.execute('STUB.buffs["Ice Barrier"] = true')
        p += lua_list(lua.eval("STUB.castDone")(11426))
        p += lua_list(tick(4, 0.25))
        if "Frostbolt" not in main():
            p.append("with the barrier up F does not attack: %r" % main())
        # the shield is gone and still cooling: no barrier line, the key attacks
        lua.execute('STUB.buffs["Ice Barrier"] = nil')
        p += lua_list(tick(4, 0.25))
        if "Frostbolt" not in main():
            p.append("with Ice Barrier on cooldown F does not attack: %r" % main())
        # cooldown over, but the press does nothing (no mana): one try, then attack
        p += lua_list(tick(140, 0.25))
        if main() != "/cast [@player] Ice Barrier":
            p.append("after the cooldown F is not Ice Barrier again: %r" % main())
        p += lua_list(lua.eval("STUB.click")("OneKeyMain", True))
        p += lua_list(tick(12, 0.25))
        if "Frostbolt" not in main():
            p.append("a barrier press that failed holds the key: %r" % main())
        # a new target: one more try
        p += lua_list(fire("PLAYER_TARGET_CHANGED"))
        p += lua_list(tick(2, 0.25))
        if main() != "/cast [@player] Ice Barrier":
            p.append("a new target does not get a new try: %r" % main())
        return p

    @S.test("hud: mage with five Frostbolts in is told to Cone of Cold (level 35), and to renew Ice Barrier")
    def _():
        p = []
        for level in (30, 35):
            lua, ns, errs, fire, tick = mage_session(level, ("icelance",))
            p += errs
            lua.execute('STUB.cooldown["Cone of Cold"] = 10')
            p += lua_list(fire("PLAYER_REGEN_DISABLED"))
            lua.execute("STUB.combat = true")
            done = lua.eval("STUB.castDone")
            for i in range(4):
                p += lua_list(done(116))
                p += lua_list(tick(8, 0.25))
            if ns.OneKeyAlert():
                p.append("level %d: a hint after four Frostbolts: %r" % (level, ns.OneKeyAlert()))
            p += lua_list(done(116))
            p += lua_list(tick(2, 0.25))
            a = ns.OneKeyAlert() or ""
            if level < 35:
                if a:
                    p.append("level %d: a Cone of Cold hint before Winter's Chill: %r" % (level, a))
                continue
            if "Cone of Cold" not in a or "Ctrl+F" not in a:
                p.append("no Cone of Cold hint at five casts: %r" % a)
            p += lua_list(done(120))
            p += lua_list(tick(2, 0.25))
            if ns.OneKeyAlert():
                p.append("the hint stays after Cone of Cold: %r" % ns.OneKeyAlert())
            # /okd cone off
            for i in range(5):
                p += lua_list(done(116))
            lua.eval("STUB.slash")("cone off")
            p += lua_list(tick(50, 0.25))
            if ns.OneKeyAlert():
                p.append("a hint with /okd cone off: %r" % ns.OneKeyAlert())
        # Frigid Power lasts a minute: a hint to cast Ice Barrier again
        lua, ns, errs, fire, tick = mage_session(40, ("icelance", "barrier"))
        p += errs
        lua.execute('STUB.buffs["Ice Barrier"] = true STUB.cooldown["Ice Barrier"] = 30')
        p += lua_list(lua.eval("STUB.castDone")(11426))
        p += lua_list(tick(4, 0.25))
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        lua.execute("STUB.combat = true")
        p += lua_list(tick(80, 0.25))
        if ns.OneKeyAlert():
            p.append("an Ice Barrier hint 20 s after the cast: %r" % ns.OneKeyAlert())
        p += lua_list(tick(160, 0.25))
        a = ns.OneKeyAlert() or ""
        if "Ice Barrier" not in a or "Ctrl+G" not in a:
            p.append("no Ice Barrier hint a minute after the cast: %r" % a)
        return p

    @S.test("macro: rogue chains its strikes, finishers and Gouge; Kidney Shot only from stealth")
    def _():
        p = []
        probe, _ = load_addon(new_lua(), ["Classes.lua"])
        CL = probe.CLASSES["ROGUE"]
        allspells = {v[1]: (v[2], k) for k, v in CL.spells.items()}
        trained = {"ss": 1, "evis": 1, "stealth": 1, "cs": 26, "gouge": 6, "kick": 12, "evasion": 8,
                   "sprint": 10, "vanish": 22, "kidney": 30, "ambush": 18, "snd": 10, "throw": 1}
        for level in (6, 10, 26, 30, 40, 60):
            spells = {sid: name for sid, (name, k) in allspells.items() if trained.get(k, 99) <= level}
            lua = new_lua()
            set_class(lua, "ROGUE", 4, level, spells)
            lua.execute("STUB.buffs = {}")
            ns, errs = load_addon(lua)
            p += errs
            fire = lua.eval("STUB.fire")
            for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
                p += lua_list(fire(e, "OneKeyDruid"))
            p += lua_list(lua.eval("STUB.tick")(2, 0.25))
            fight = ns.OneKeyMacros.fight or ""
            seq = next((l for l in fight.split("\n") if l.startswith("/castsequence")), "")
            # two strikes before the first finisher: one that misses still
            # moves the sequence on, and a finisher with no point holds the key
            if level >= 10 and not seq.split("reset=target ")[-1].startswith("Sinister Strike, Sinister Strike, Slice and Dice, "):
                p.append("level %d: Slice and Dice is not the first finisher, after two strikes: %r" % (level, seq))
            if level >= 26 and "/cast [stealth] Cheap Shot\n" not in fight:
                p.append("level %d: no Cheap Shot opener from stealth" % level)
            # the stun lock is for the pull from stealth only (owner,
            # 8.12.2026): no Kidney Shot in the open fight at any level
            if "Kidney Shot" in fight:
                p.append("level %d: Kidney Shot is in the open fight's chain: %r" % (level, seq))
            if "Gouge" not in seq or "Eviscerate" not in seq:
                p.append("level %d: no Gouge and finisher in the chain: %r" % (level, seq))
            elif level >= 10:
                # three points for each Eviscerate: three strikes after Slice
                # and Dice, then Gouge's point and two strikes (0.46.6)
                tail_ = "Slice and Dice, " + "Sinister Strike, " * 3 + "Eviscerate, Gouge, Sinister Strike, Sinister Strike, Eviscerate"
                if not seq.endswith(tail_):
                    p.append("level %d: an Eviscerate with fewer than three combo points in the chain: %r" % (level, seq))
            elif not seq.endswith("reset=target " + "Sinister Strike, " * 4 + "Eviscerate, Gouge, " + "Sinister Strike, " * 3 + "Eviscerate"):
                # before Slice and Dice: four points, Gouge, three strikes
                p.append("level %d: the chain before Slice and Dice changed: %r" % (level, seq))
            if len(fight) > MACRO_LIMIT:
                p.append("level %d: %d chars" % (level, len(fight)))
        return p

    @S.test("macro: rogue in stealth gets the stun lock on F (Cheap Shot, a strike, Gouge, Kidney Shot); out of stealth the usual chain")
    def _():
        p = []
        probe, _ = load_addon(new_lua(), ["Classes.lua"])
        CL = probe.CLASSES["ROGUE"]
        allspells = {v[1]: (v[2], k) for k, v in CL.spells.items()}
        trained = {"ss": 1, "evis": 1, "stealth": 1, "cs": 26, "gouge": 6, "kick": 12, "evasion": 8,
                   "sprint": 10, "vanish": 22, "kidney": 30, "ambush": 18, "snd": 10, "throw": 1}
        for level in (7, 27, 30, 45):
            spells = {sid: name for sid, (name, k) in allspells.items() if trained.get(k, 99) <= level}
            lua = new_lua()
            set_class(lua, "ROGUE", 4, level, spells)
            lua.execute('STUB.buffs = {} STUB.targetName = "Boar" STUB.targetLevel = %d STUB.targetClass = "normal"' % level)
            ns, errs = load_addon(lua)
            p += errs
            fire, tick = lua.eval("STUB.fire"), lua.eval("STUB.tick")
            for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
                p += lua_list(fire(e, "OneKeyDruid"))
            p += lua_list(tick(4, 0.25))
            key = lambda: macro_attrs(lua).get("OneKeyMain:macrotext", "")
            plain = key()
            lua.execute("STUB.stealthed = true")
            p += lua_list(tick(4, 0.25))
            hid = key()
            seq = next((l for l in hid.split("\n") if l.startswith("/castsequence")), "")
            if level < 26:
                if hid != plain:
                    p.append("level %d (no Cheap Shot): stealth changed F: %r" % (level, hid))
                continue
            if not hid.startswith("/targetenemy [noharm][dead]\n/cast [stealth] Cheap Shot\n"):
                p.append("level %d: in stealth F does not open with Cheap Shot: %r" % (level, hid))
            # the guides' base opener: Gouge before Kidney Shot (four points)
            want = ("Sinister Strike, Gouge, Kidney Shot, " if level >= 30 else "Sinister Strike, Gouge, ")
            if not seq.split("reset=combat ")[-1].startswith(want) or not seq.endswith("Eviscerate") or "reset=combat " not in seq:
                p.append("level %d: the stun lock is %r" % (level, seq))
            if hid == plain:
                p.append("level %d: in stealth F is the usual chain" % level)
            if len(hid) > MACRO_LIMIT:
                p.append("level %d: %d chars" % (level, len(hid)))
            # attacked first in stealth (no F press): the usual chain for the fight
            p += lua_list(fire("PLAYER_REGEN_DISABLED"))
            lua.execute("STUB.combat = true STUB.stealthed = false")
            p += lua_list(tick(4, 0.25))
            if key() != plain:
                p.append("level %d: attacked first, the stun lock stayed on the key: %r" % (level, key()))
            lua.execute("STUB.combat = false")
            p += lua_list(fire("PLAYER_REGEN_ENABLED"))
            lua.execute("STUB.stealthed = true")
            p += lua_list(tick(6, 0.25))
            # the pull with F (Cheap Shot): in combat the key keeps the chain; after the fight the usual one
            p += lua_list(lua.eval("STUB.click")("OneKeyMain", True))
            p += lua_list(fire("PLAYER_REGEN_DISABLED"))
            lua.execute("STUB.combat = true STUB.stealthed = false")
            p += lua_list(tick(4, 0.25))
            if key() != hid:
                p.append("level %d: the stun lock left the key in the fight" % level)
            lua.execute("STUB.combat = false")
            p += lua_list(fire("PLAYER_REGEN_ENABLED"))
            p += lua_list(tick(4, 0.25))
            if key() != plain:
                p.append("level %d: after the fight F is not the usual chain: %r" % (level, key()))
        # the log keeps the combo points a rogue's Kidney Shot was spent on
        lua.eval("STUB.slash")("log on")
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        lua.execute("STUB.combat = true STUB.combo = 3")
        p += lua_list(fire("UNIT_POWER_UPDATE", "player", "COMBO_POINTS"))
        lua.execute("STUB.combo = 0")
        p += lua_list(lua.eval("STUB.castDone")(408))
        ks = [str(l).split("|") for l in lua_list(lua.eval("OneKeyDruidDB.lines")) if "|A|Kidney Shot" in str(l)]
        if not ks or ks[-1][3:] != ["3"]:
            p.append("Kidney Shot is not logged with its three combo points: %r" % ks)
        # a higher rank has its own ID: known by its name
        lua.execute('STUB.names[6761] = "Eviscerate" STUB.combo = 5')
        p += lua_list(fire("UNIT_POWER_UPDATE", "player", "COMBO_POINTS"))
        p += lua_list(lua.eval("STUB.castDone")(6761))
        ev = [str(l).split("|") for l in lua_list(lua.eval("OneKeyDruidDB.lines")) if "|A|Eviscerate" in str(l)]
        if not ev or ev[-1][3:] != ["5"]:
            p.append("Eviscerate rank 4 is not logged with its five combo points: %r" % ev)
        lua.execute("STUB.combat = false")
        p += lua_list(fire("PLAYER_REGEN_ENABLED"))
        p += lua_list(tick(4, 0.25))
        # energy and the like change all the time: none of it rebuilds the macros
        lua.execute('STUB.attrs["OneKeyHeal:macrotext"] = "MARK"')
        for _ in range(3):
            p += lua_list(fire("UNIT_POWER_UPDATE", "player", "ENERGY"))
        p += lua_list(tick(4, 0.25))
        if str(lua.eval('STUB.attrs["OneKeyHeal:macrotext"]')) != "MARK":
            p.append("a power update rebuilt the macros")
        return p

    @S.test("mage: in a fight the HUD says when Frostbolt does not reach yet (text only), and stops when it does")
    def _():
        p = []
        lua, ns, errs, fire, tick = mage_session(10, drop=("water", "food"))
        p += errs
        lua.execute('STUB.buffs = { ["Arcane Intellect"] = true, ["Frost Armor"] = true } STUB.targetName = "Wolf" '
                    'STUB.inRange = { Fireball = true, Frostbolt = false }')
        p += lua_list(tick(2, 0.25))
        if "RANGE" in (ns.OneKeyAlert() or ""):
            p.append("out of a fight the range text shows: %r" % ns.OneKeyAlert())
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        lua.execute("STUB.combat = true")
        p += lua_list(tick(2, 0.25))
        a = ns.OneKeyAlert() or ""
        if "OUT OF Frostbolt RANGE" not in a or "F waits" not in a:
            p.append("Frostbolt out of range in a fight: no hint: %r" % a)
        lua.execute('STUB.inRange = { Fireball = true, Frostbolt = true }')
        p += lua_list(tick(2, 0.25))
        if "RANGE" in (ns.OneKeyAlert() or ""):
            p.append("Frostbolt reaches: the hint stays: %r" % ns.OneKeyAlert())
        lua.execute('STUB.inRange = nil')
        p += lua_list(tick(2, 0.25))
        if "RANGE" in (ns.OneKeyAlert() or ""):
            p.append("the client gives no answer: the hint is shown: %r" % ns.OneKeyAlert())
        return p

    @S.test("mage: the opener follows the mob's way - away: two Fireballs, standing or coming closer: one, up close and not yet known: as the distance says")
    def _():
        p = []
        lua, ns, errs, fire, tick = mage_session(10, drop=("water", "food"))
        p += errs
        lua.execute('STUB.buffs = { ["Arcane Intellect"] = true, ["Frost Armor"] = true } STUB.targetLevel = 10 '
                    'STUB.castTime = { Fireball = 2000, Frostbolt = 1800 }')
        main = lambda: macro_attrs(lua).get("OneKeyMain:macrotext", "")
        far = {"Fireball": True, "Frostbolt": False, "Fire Blast": False}
        mid = {"Fireball": True, "Frostbolt": True, "Fire Blast": False}
        near = {"Fireball": True, "Frostbolt": True, "Fire Blast": True}
        gone = {"Fireball": False, "Frostbolt": False, "Fire Blast": False}
        n = [0]
        fast = {"Fireball": 2000, "Frostbolt": 1800}  # the distance alone says two from far
        slow = {"Fireball": 3000, "Frostbolt": 2500}  # the distance alone says one
        def walk(name, steps, casts=fast):
            """steps: the reaches at each half second, the same target throughout"""
            n[0] += 1
            lua.execute("STUB.castTime = { %s }" % ", ".join("%s = %d" % kv for kv in casts.items()))
            lua.execute('STUB.targetName = "%s%d"' % (name, n[0]))
            for r in steps:
                lua.execute("STUB.inRange = { %s }" % ", ".join('["%s"] = %s' % (k, "true" if v else "false") for k, v in r.items()))
                p.extend(lua_list(tick(2, 0.25)))
            return main()
        two, one = "Fireball, Fireball, null", "reset=target Fireball, null"
        m = walk("Away", (mid, mid, mid, far, far), slow)
        if two not in m:
            p.append("moving away (middle to far): not two Fireballs: %r" % m)
        m = walk("Away2", (far, far, far, gone, gone), slow)
        if two not in m:
            p.append("moving away (far to out of range): not two Fireballs: %r" % m)
        m = walk("Still", (far, far, far, far, far))
        if two in m or one not in m:
            p.append("standing far: not one Fireball: %r" % m)
        m = walk("Closer", (far, far, mid, mid, mid))
        if two in m or one not in m:
            p.append("coming closer from far: not one Fireball: %r" % m)
        m = walk("Close", (mid, mid, near, near, near))
        if "Fireball" in m:
            p.append("up close: an opener: %r" % m)
        m = walk("Known", (far,))
        if two not in m:
            p.append("not known yet: the distance says two (short casts): %r" % m)
        m = walk("KnownSlow", (far,), slow)
        if two in m or one not in m:
            p.append("not known yet: the distance says one (long casts): %r" % m)
        # the player's own steps tell nothing of the mob: no way is read while he moves
        lua.execute("STUB.speed = 7")
        m = walk("Moving", (mid, mid, mid, far, far), slow)
        lua.execute("STUB.speed = 0")
        if two in m or one not in m:
            p.append("the player moving: no way is read, the distance says one (long casts): %r" % m)
        return p

    @S.test("mage: the opener by distance - two Fireballs from far with a short cast, one from the middle, none up close; /okd opener fixes it; G keeps the potion reachable")
    def _():
        p = []
        count = None
        # the arithmetic: d yards, opener cast, slow cast, at most
        lua, ns, errs, fire, tick = mage_session(10, drop=("water", "food"))
        p += errs
        count = ns.OneKeyOpenerCount
        for d, c_open, c_slow, want in ((32, 2.0, 1.8, 2), (25, 2.0, 1.8, 1), (12, 2.0, 1.8, 0),
                                        (32, 3.0, 2.5, 1), (25, 3.0, 2.5, 1), (12, 3.0, 2.5, 0),
                                        (33, 1.5, 1.5, 2), (32, 3.5, 3.0, 1)):
            got = count(d, c_open, c_slow, 2)
            if got != want:
                p.append("%d yd, Fireball %.1f s, Frostbolt %.1f s: %d openers, expected %d" % (d, c_open, c_slow, got, want))
        # on the key: a level 10 mage (2.0 s Fireball, 1.8 s Frostbolt) and a target
        lua.execute('STUB.buffs = { ["Arcane Intellect"] = true, ["Frost Armor"] = true } '
                    'STUB.targetName = "Wolf" STUB.targetLevel = 10 '
                    'STUB.castTime = { Fireball = 2000, Frostbolt = 1800 }')
        main = lambda: macro_attrs(lua).get("OneKeyMain:macrotext", "")
        seen = [0]
        def at(inrange):
            # a new target each time: the mob's way is not known yet (it is tested apart)
            seen[0] += 1
            lua.execute('STUB.targetName = "Wolf%d"' % seen[0])
            lua.execute("STUB.inRange = { %s }" % ", ".join('["%s"] = %s' % (k, "true" if v else "false") for k, v in inrange.items()))
            return lua_list(tick(2, 0.25))
        cases = (("far: only Fireball reaches", {"Fireball": True, "Frostbolt": False, "Fire Blast": False}, "Fireball, Fireball, null"),
                 ("middle: Frostbolt reaches", {"Fireball": True, "Frostbolt": True, "Fire Blast": False}, "reset=target Fireball, null"),
                 ("close: Fire Blast reaches", {"Fireball": True, "Frostbolt": True, "Fire Blast": True}, None),
                 ("too far yet", {"Fireball": False, "Frostbolt": False, "Fire Blast": False}, "Fireball, Fireball, null"))
        for what, inrange, want in cases:
            p += at(inrange)
            m = main()
            if (want and want not in m) or (not want and "Fireball" in m) or "Frostbolt" not in m:
                p.append("%s: %r" % (what, m))
        # the macro chosen for the pull stays when the fight begins
        p += at(cases[0][1])
        chosen = main()
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        lua.execute("STUB.combat = true")
        p += lua_list(tick(2, 0.25))
        if main() != chosen or "Fireball, Fireball, null" not in chosen:
            p.append("the opener chosen for the pull is replaced as the fight begins: %r" % main())
        v = [str(x) for x in lua.eval("STUB.violations").values()]
        if v:
            p.append("the opener touched secure state in the fight: %r" % v[:2])
        lua.execute("STUB.combat = false")
        p += lua_list(fire("PLAYER_REGEN_ENABLED"))
        # attacked first, with a buff still on the key: the plain fight macro
        lua.execute('STUB.buffs = {} STUB.targetName = nil')
        p += lua_list(tick(2, 0.25))
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        if "Fireball" in main() or "Frostbolt" not in main():
            p.append("attacked first: the key is not the plain fight macro: %r" % main())
        lua.execute('STUB.combat = false')
        p += lua_list(fire("PLAYER_REGEN_ENABLED"))
        # the client does not say what reaches: one Fireball
        lua.execute('STUB.buffs = { ["Arcane Intellect"] = true, ["Frost Armor"] = true } STUB.targetName = "Wolf" STUB.inRange = nil')
        p += lua_list(tick(2, 0.25))
        if "reset=target Fireball, null" not in main():
            p.append("no range answer: not one Fireball: %r" % main())
        # below level 6 there is no Fire Blast to tell "close": one Fireball at most
        lua5, ns5, errs5, fire5, tick5 = mage_session(5, drop=("water", "food"))
        p += errs5
        lua5.execute('STUB.buffs = { ["Frost Armor"] = true } STUB.targetName = "Wolf" STUB.targetLevel = 5 '
                     'STUB.castTime = { Fireball = 1500, Frostbolt = 1500 } STUB.inRange = { Fireball = true, Frostbolt = false }')
        p += lua_list(tick5(2, 0.25))
        m5 = macro_attrs(lua5).get("OneKeyMain:macrotext", "")
        if "Fireball, Fireball" in m5 or "reset=target Fireball, null" not in m5:
            p.append("level 5 (no Fire Blast): not one Fireball: %r" % m5)
        # a count that is not a whole number (a hand-edited setting) still gives a macro
        lua.execute("OneKeyDruidDB.opener = 1.5")
        p += lua_list(tick(2, 0.25))
        if "Frostbolt" not in main():
            p.append("opener 1.5: the key has no fight macro: %r" % main())
        lua.execute("OneKeyDruidDB.opener = nil")
        # /okd opener N fixes the count, whatever the distance
        slash = lua.eval("STUB.slash")
        p += at(cases[2][1])
        for n, want in ((2, "Fireball, Fireball, null"), (1, "reset=target Fireball, null"), (0, None)):
            slash("opener %d" % n)
            p += lua_list(tick(2, 0.25))
            m = main()
            if (want and want not in m) or (not want and "Fireball" in m):
                p.append("/okd opener %d up close: %r" % (n, m))
        slash("opener auto")
        slash("opener 99")
        p += lua_list(tick(2, 0.25))
        if "Fireball" in main():
            p.append("/okd opener auto does not go back to the distance: %r" % main())
        # G: the sequence ends in null, so once through it lets the potion
        # line run; its reset (25 s) is not shorter than its longest cooldown
        CL = ns.CLASSES.MAGE
        seq = CL.sos[2]
        longest = max(CL.alert.cd[k] or 0 for k in seq[2].values())
        if not str(seq[4]).isdigit():
            p.append("G: the sequence resets on more than time (%r): after a fight it would stand on a spell still cooling" % seq[4])
        reset = int(str(seq[4]).split("/")[0])
        if not seq.stop or reset < longest:
            p.append("G: the sequence does not end, or resets (%d s) before its longest cooldown (%d s)" % (reset, longest))
        if CL.sos[3][1] != "potion":
            p.append("G: the potion is not the last line")
        return p

    @S.test("hud: mage hit in melee is told to Frost Nova, then Ice Lance")
    def _():
        lua, ns, p, fire, tick = mage_session(20, ("icelance",))
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        lua.execute("STUB.combat = true")
        p += lua_list(tick(2, 0.25))
        if ns.OneKeyAlert():
            p.append("a hint before any hit: %r" % ns.OneKeyAlert())
        p += lua_list(fire("UNIT_COMBAT", "player", "WOUND", "", 30, 1))
        p += lua_list(tick(2, 0.25))
        a = ns.OneKeyAlert() or ""
        if "Frost Nova" not in a or "IN MELEE: G " not in a:
            p.append("no Frost Nova hint on the emergency key after a melee hit: %r" % a)
        p += lua_list(fire("UNIT_SPELLCAST_SUCCEEDED", "player", "cast-1", 122))
        p += lua_list(tick(2, 0.25))
        a = ns.OneKeyAlert() or ""
        if "Ice Lance" not in a:
            p.append("no Ice Lance hint after Frost Nova: %r" % a)
        lua.execute("STUB.combat = false")
        p += lua_list(fire("PLAYER_REGEN_ENABLED"))
        p += lua_list(tick(2, 0.25))
        if ns.OneKeyAlert():
            p.append("the hint stays after the fight: %r" % ns.OneKeyAlert())
        return p

    # The client stops a macro at the first spell or item that fails (on
    # cooldown, out of range, wrong target, not behind); only a failed
    # usable-check (no mana, not learned, reactive not ready) or a false
    # [condition] skips a line. So anything that can fail that way may only
    # be the last thing a macro tries.
    MAY_FAIL = ("Aimed Shot", "Summon Hawk", "Mortal Strike", "Bloodthirst", "Holy Strike", "Kidney Shot",
                "Slice and Dice",
                "Fire Blast", "Frost Nova", "Cone of Cold", "Ice Lance", "Mind Blast", "Arcane Shot",
                "Stormstrike", "Enrage", "Feral Charge", "Bash", "Nature's Grasp", "Hibernate",
                "Ice Barrier", "Evasion", "Feign Death", "Divine Shield", "Divine Protection", "Lay on Hands",
                "Retaliation", "Intimidating Shout", "Psychic Scream", "Death Coil", "Stoneclaw Totem", "Gouge",
                "Shred", "Ravage", "Backstab", "Ambush", "Overpower", "Execute", "Thunder Clap",
                "Judgement", "Earth Shock", "/use [combat]")

    def may_fail_early(text):
        acts = [l for l in text.split("\n") if l.startswith(("/cast", "/use"))]
        out = []
        def only(line, word, other):
            groups = re.findall(r"\[([^\]]*)\]", line)
            # every alternative has its own condition: "[combat] X; Y" does not count
            clauses = line.split(" ", 1)[1].split(";") if " " in line else []
            if not clauses or not all(c.strip().startswith("[") for c in clauses):
                return False
            return bool(groups) and all(word in g.split(",") and other not in g.split(",") for g in groups)
        for k, l in enumerate(acts[:-1]):
            # A line for a fight only, with nothing but out-of-combat lines
            # after it (the druid's Shift: Bash in a fight, the heal out of
            # one, 0.58.0): never both in one press.
            if only(l, "combat", "nocombat") and all(only(x, "nocombat", "combat") for x in acts[k + 1:]):
                continue
            # The one exception: a sequence that ends (", null") and is reset
            # by time alone, no shorter than its longest cooldown, whose
            # spells are on no other key (the mage's G; both conditions are
            # tested in "mage: the opener by distance" and "macro: mage F").
            # It stands on a spell that is not ready only if another key
            # used that spell, or the reset came early.
            if re.match(r"^/castsequence reset=\d+ [^\n]*, null$", l):
                continue
            # A line for out of stealth only and a last line for stealth only
            # (the druid's Ctrl+F loop and its Prowl opener, 0.48.0): never
            # both in one press, so the one cannot stop the other.
            if ",nostealth]" in l and ",stealth]" in acts[-1] and "nostealth" not in acts[-1]:
                continue
            for cd in MAY_FAIL:
                if cd in l:
                    out.append("%r can fail and comes before %r" % (l, acts[-1]))
        return out

    @S.test("macro: nothing that can fail comes before another spell (F, G and the druid keys)")
    def _():
        p = []
        probe, _ = load_addon(new_lua(), ["Classes.lua"])
        for cls, cid in (("MAGE", 8), ("WARRIOR", 1), ("ROGUE", 4), ("HUNTER", 3), ("PRIEST", 5),
                         ("WARLOCK", 9), ("PALADIN", 2), ("SHAMAN", 7)):
            CL = probe.CLASSES[cls]
            spells = {v[1]: v[2] for v in CL.spells.values()}
            lua = new_lua()
            set_class(lua, cls, cid, 60, spells)
            lua.execute("STUB.buffs = {}")
            ns, errs = load_addon(lua)
            p += errs
            fire = lua.eval("STUB.fire")
            for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
                p += lua_list(fire(e, "OneKeyDruid"))
            p += lua_list(lua.eval("STUB.tick")(4, 0.25))
            M = ns.OneKeyMacros
            if not M.fight:
                p.append("%s: no fight macro" % cls.lower())
            for k in ("fight", "sos"):
                p += ["%s %s: %s" % (cls.lower(), k, x) for x in may_fail_early(M[k] or "")]
            if cls == "PRIEST":
                for l in (M.fight or "").split("\n"):
                    if l.startswith("/cast") and "nochanneling" not in l:
                        p.append("priest: %r would cut Mind Flay short" % l)
        for level in (12, 22, 30, 40):
            lua = new_lua()
            nsl, _ = load_addon(lua, ["Logic.lua"])
            for mode in ("bear", "cat"):
                o = druid_macros(lua, nsl, level, mode)
                for k in ("fight", "fightBite", "sos", "cc", "heal", "catpull", "behind", "nuke", "free"):
                    p += ["druid %d %s %s: %s" % (level, mode, k, x) for x in may_fail_early(o[k] or "")]
                if level >= 10 and "Rejuvenation" not in (o.sos or "") and mode == "cat":
                    p.append("druid %d: G has no heal: %r" % (level, o.sos))
        return p

    @S.test("macro: every class keeps its main spell, and no enemy means only targeting")
    def _():
        p = []
        probe, _ = load_addon(new_lua(), ["Classes.lua"])
        for cls, cid in (("MAGE", 8), ("WARRIOR", 1), ("ROGUE", 4), ("HUNTER", 3), ("PRIEST", 5),
                         ("WARLOCK", 9), ("PALADIN", 2), ("SHAMAN", 7)):
            CL = probe.CLASSES[cls]
            # a character has one strike talent
            spells = {v[1]: v[2] for v in CL.spells.values() if v[2] != "Bloodthirst"}
            # the main spell: the last fight line that names a spell
            last = None
            for i in range(1, len(CL.fight) + 1):
                e = CL.fight[i]
                # a line for another build (need / without a spell) is not this character's
                have = set(spells.values())
                if e["need"] and CL.spells[e["need"]] and CL.spells[e["need"]][2] not in have:
                    continue
                wo = e["without"]
                if wo and isinstance(wo, str) and CL.spells[wo] and CL.spells[wo][2] in have:
                    continue
                if e[1] in ("cast", "once"):
                    last = CL.spells[e[2]][2]
                elif e[1] == "seq":
                    last = CL.spells[e[2][1]][2]
            lua = new_lua()
            set_class(lua, cls, cid, 60, spells)
            lua.execute("STUB.buffs = {} STUB.targetName = nil")
            ns, errs = load_addon(lua)
            p += errs
            fire, tick = lua.eval("STUB.fire"), lua.eval("STUB.tick")
            for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
                p += lua_list(fire(e, "OneKeyDruid"))
            p += lua_list(tick(4, 0.25))
            fight = ns.OneKeyMacros.fight or ""
            if last and last not in fight:
                p.append("%s: main spell %s fell out of the fight macro (%d chars)" % (cls.lower(), last, len(fight)))
            main = macro_attrs(lua).get("OneKeyMain:macrotext", "")
            # a buff or a conjure is fine; an attack is not
            if "[harm" in main or "/startattack" in main:
                p.append("%s: with no target the key does more than target: %r" % (cls.lower(), main[:60]))
        return p

    @S.test("warlock: DoTs once, then the wand; Shadow Bolt only with no wand; a press keeps Drain Life")
    def _():
        p = []
        probe, _ = load_addon(new_lua(), ["Classes.lua"])
        spells = {v[1]: v[2] for v in probe.CLASSES["WARLOCK"].spells.values()}
        for wand in (True, False):
            lua = new_lua()
            set_class(lua, "WARLOCK", 9, 30, spells)
            lua.execute("STUB.buffs = {} STUB.wand = %s" % ("true" if wand else "false"))
            ns, errs = load_addon(lua)
            p += errs
            fire = lua.eval("STUB.fire")
            for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
                p += lua_list(fire(e, "OneKeyDruid"))
            p += lua_list(lua.eval("STUB.tick")(4, 0.25))
            f = ns.OneKeyMacros.fight or ""
            acts = [l for l in f.split("\n") if l.startswith(("/cast", "/use"))]
            for dot in ("Corruption", "Curse of Agony", "Siphon Life"):
                if not any(dot in l and l.startswith("/castsequence") and l.endswith("null") for l in acts):
                    p.append("wand=%s: %s is not cast once per target: %r" % (wand, dot, f))
            if "Immolate" in f:
                p.append("Immolate costs too much mana for F: %r" % f)
            last = acts[-1] if acts else ""
            if wand and ("!Shoot" not in last or "Shadow Bolt" in f):
                p.append("with a wand the filler must be the wand, last: %r" % f)
            if not wand and ("Shadow Bolt" not in last or "Shoot" in f):
                p.append("with no wand the filler must be Shadow Bolt: %r" % f)
            for l in acts:
                if "nochanneling" not in l:
                    p.append("%r would cut Drain Life short" % l)
            if "Drain Life" not in (ns.OneKeyMacros.heal or "") or "Life Tap" not in (ns.OneKeyMacros.free or ""):
                p.append("Drain Life on Shift+F and Life Tap on Shift+G expected")
            if "Immolate" not in (ns.OneKeyMacros.behind or ""):
                p.append("Ctrl+F burst lost Immolate")
        return p

    def class_session(cls, cid, level, drop=(), setup=""):
        probe, _ = load_addon(new_lua(), ["Classes.lua"])
        spells = {v[1]: v[2] for v in probe.CLASSES[cls].spells.values() if v[2] not in drop}
        lua = new_lua()
        set_class(lua, cls, cid, level, spells)
        lua.execute("STUB.buffs = {} " + setup)
        ns, errs = load_addon(lua)
        fire, tick = lua.eval("STUB.fire"), lua.eval("STUB.tick")
        for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
            errs += lua_list(fire(e, "OneKeyDruid"))
        errs += lua_list(tick(4, 0.25))
        return lua, ns, errs, fire, tick

    def in_combat(lua, fire, tick):
        errs = lua_list(fire("PLAYER_REGEN_DISABLED"))
        lua.execute("STUB.combat = true")
        return errs + lua_list(tick(2, 0.25))

    @S.test("warrior: F is Rend once and Heroic Strike; with a strike talent Rend and the strike; the HUD names Overpower and Execute")
    def _():
        p = []
        strikes = ("Mortal Strike", "Bloodthirst")
        lua, ns, errs, fire, tick = class_session("WARRIOR", 1, 30, drop=strikes)
        p += errs
        M = ns.OneKeyMacros
        f = M.fight or ""
        if "Overpower" in f or "Execute" in f:
            p.append("a spell that is mostly unusable is on F: %r" % f)
        if "Rend, null" not in f or not f.endswith("!Heroic Strike"):
            p.append("F lacks Rend once or Heroic Strike: %r" % f)
        if "Overpower" not in (M.behind or "") or "Execute" not in (M.heal or ""):
            p.append("Overpower on Ctrl+F and Execute on Shift+F expected: %r / %r" % (M.behind, M.heal))
        if "Bloodrage" not in (M.free or ""):
            p.append("Bloodrage on Shift+G expected: %r" % M.free)
        for have in strikes:
            lua, ns, errs, fire, tick = class_session("WARRIOR", 1, 40, drop=[x for x in strikes if x != have],
                                                      setup='STUB.targetName = "Boar" STUB.usable = { Overpower = false, Execute = false }')
            p += errs
            f = ns.OneKeyMacros.fight or ""
            if "Rend, null" not in f or not f.endswith("/cast [harm,nodead] " + have) or "Heroic Strike" in f:
                p.append("with %s, F is not Rend once and the strike last: %r" % (have, f))
            p += in_combat(lua, fire, tick)
            if ns.OneKeyAlert():
                p.append("a hint with nothing usable: %r" % ns.OneKeyAlert())
            lua.execute("STUB.usable.Overpower = true")
            p += lua_list(tick(2, 0.25))
            a = ns.OneKeyAlert() or ""
            if "OVERPOWER" not in a or "Ctrl+F" not in a:
                p.append("no Overpower hint after a dodge: %r" % a)
            lua.execute("STUB.usable.Overpower = false STUB.usable.Execute = true")
            p += lua_list(tick(2, 0.25))
            a = ns.OneKeyAlert() or ""
            if "EXECUTE" not in a or "Shift+F" not in a:
                p.append("no Execute hint: %r" % a)
        return p

    @S.test("druid: in Prowl F never leaves the form for a buff or a heal, and Shift+F does nothing with an enemy targeted")
    def _():
        p = []
        lua = new_lua()
        set_class(lua, "DRUID", 11, 29, druid_spells(29))
        lua.execute('STUB.buffs = { ["Mark of the Wild"] = true } STUB.form = 3')
        ns, errs = load_addon(lua)
        p += errs
        fire, tick = lua.eval("STUB.fire"), lua.eval("STUB.tick")
        for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
            p += lua_list(fire(e, "OneKeyDruid"))
        main = lambda: macro_attrs(lua).get("OneKeyDruidButton:macrotext", "")
        p += lua_list(tick(4, 0.25))
        if "Thorns" not in main():
            p.append("out of Prowl, no target: Thorns is not offered: %r" % main())
        lua.execute('STUB.stealthed = true STUB.buffs.Prowl = true STUB.targetName = "Blackrock Champion" STUB.targetLevel = 28')
        p += lua_list(fire("PLAYER_TARGET_CHANGED"))
        p += lua_list(tick(4, 0.25))
        t = main()
        if "Thorns" in t or "cancelform" in t or "Rejuvenation" in t:
            p.append("in Prowl behind a mob F leaves the form: %r" % t)
        lua.execute('STUB.targetName = nil')
        p += lua_list(fire("PLAYER_TARGET_CHANGED"))
        p += lua_list(tick(4, 0.25))
        if "Thorns" in main():
            p.append("in Prowl with no target F casts Thorns: %r" % main())
        h = macro_attrs(lua).get("OneKeyDruidHeal:macrotext", "")
        if not h.startswith("/stopmacro [form:3,stealth,harm,nodead]\n") or h.index("/cancelform") < h.index("/stopmacro [combat]"):
            p.append("Shift+F in Prowl with an enemy leaves the form: %r" % h)
        return p

    @S.test("pvp: a warrior or paladin picked out of the fight: the big text says the bear comes before the stun (0.55.4)")
    def _():
        p = []
        lua = new_lua()
        set_class(lua, "DRUID", 11, 33, druid_spells(33))
        lua.execute('STUB.buffs = { ["Mark of the Wild"] = true, ["Thorns"] = true } STUB.form = 3 STUB.inRange = {} '
                    'STUB.targetName = "Someone" STUB.targetLevel = 32 STUB.targetClass = "normal" STUB.targetIsPlayer = true STUB.targetClassFile = "WARRIOR"')
        ns, errs = load_addon(lua)
        p += errs
        fire, tick = lua.eval("STUB.fire"), lua.eval("STUB.tick")
        for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
            p += lua_list(fire(e, "OneKeyDruid"))
        lua.eval("STUB.slash")("sos G")
        p += lua_list(tick(6, 0.25))
        p += lua_list(fire("PLAYER_TARGET_CHANGED"))
        p += lua_list(tick(4, 0.25))
        big = lambda: ns.DruidAlert() or ""
        if "BEFORE THE STUN" not in big() or "Shift+G" not in big() or "WARRIOR" not in big():
            p.append("a warrior picked as a cat, the big text says %r" % big())
        lua.execute('STUB.buffs["Prowl"] = true')
        p += lua_list(tick(4, 0.25))
        if "OPEN from behind" not in big() or "Ctrl+F" not in big() or "Shift+G" not in big():
            p.append("a warrior picked in Prowl, the big text says %r" % big())
        lua.execute('STUB.buffs["Prowl"] = nil')
        p += lua_list(tick(4, 0.25))
        lua.execute('STUB.targetClassFile = "PALADIN"')
        p += lua_list(fire("PLAYER_TARGET_CHANGED"))
        p += lua_list(tick(4, 0.25))
        if "BEFORE THE STUN" not in big():
            p.append("a paladin: %r" % big())
        for cls in ("MAGE", "ROGUE", "PRIEST"):
            lua.execute('STUB.targetClassFile = "%s"' % cls)
            p += lua_list(fire("PLAYER_TARGET_CHANGED"))
            p += lua_list(tick(4, 0.25))
            if "BEFORE THE STUN" in big():
                p.append("%s is told the bear: %r" % (cls, big()))
        lua.execute('STUB.targetClassFile = "WARRIOR" STUB.targetIsPlayer = false')
        p += lua_list(fire("PLAYER_TARGET_CHANGED"))
        p += lua_list(tick(4, 0.25))
        if "BEFORE THE STUN" in big():
            p.append("a mob is told the bear: %r" % big())
        lua.execute('STUB.targetIsPlayer = true STUB.form = 1')
        p += lua_list(fire("PLAYER_TARGET_CHANGED"))
        p += lua_list(tick(4, 0.25))
        if "BEFORE THE STUN" in big():
            p.append("a bear is told the bear: %r" % big())
        lua.execute("STUB.form = 3")
        p += lua_list(tick(4, 0.25))
        lua.eval("STUB.slash")("interrupt off")
        p += lua_list(tick(4, 0.25))
        if "BEFORE THE STUN" in big():
            p.append("/okd interrupt off leaves the text on: %r" % big())
        lua.eval("STUB.slash")("interrupt on")
        p += lua_list(tick(4, 0.25))
        lua.execute("STUB.combat = true")
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        p += lua_list(tick(4, 0.25))
        if "BEFORE THE STUN" in big():
            p.append("in the fight the text stays: %r" % big())
        return p

    @S.test("pvp: in a battleground a hidden or missing target gets the PvP chain, never DO NOT PULL; Ctrl+F against a player has no Rake; the log says what the client shows")
    def _():
        p = []
        lua = new_lua()
        set_class(lua, "DRUID", 11, 40, druid_spells(40))
        lua.execute('STUB.buffs = { ["Mark of the Wild"] = true, ["Thorns"] = true } STUB.form = 3 STUB.inRange = {} '
                    'STUB.instance = "pvp" STUB.targetName = "Someone" STUB.targetLevel = 45 STUB.targetClass = "normal" STUB.targetIsPlayer = "secret" STUB.targetPower = "RAGE"')
        ns, errs = load_addon(lua)
        p += errs
        fire, tick = lua.eval("STUB.fire"), lua.eval("STUB.tick")
        for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
            p += lua_list(fire(e, "OneKeyDruid"))
        main = lambda: macro_attrs(lua).get("OneKeyDruidButton:macrotext", "")
        ctrl = lambda: macro_attrs(lua).get("OneKeyDruidBehind:macrotext", "")
        def look():
            q = lua_list(fire("PLAYER_TARGET_CHANGED"))
            return q + lua_list(tick(4, 0.25))
        def fight():
            lua.execute("STUB.combat = false")
            q = lua_list(fire("PLAYER_REGEN_ENABLED")) + look()
            q += lua_list(fire("PLAYER_REGEN_DISABLED"))
            lua.execute("STUB.combat = true")
            q += lua_list(tick(2, 0.25))
            lines = [str(v) for v in lua.eval("OneKeyDruidDB.lines").values()]
            return q, lines
        p += look()
        hud = str(ns.DruidHud() or "") + str(ns.DruidAlert() or "")
        if "DO NOT PULL" in hud:
            p.append("a battleground holds the key on a hidden player: %r" % hud)
        if "Rake" in ctrl() or "Shred" not in ctrl() or "Ravage" not in ctrl() or len(ctrl()) > 255:
            p.append("Ctrl+F against a player: %r" % ctrl())
        if "/startattack [harm,nostealth]" not in ctrl():
            p.append("Ctrl+F against a player attacks out of Prowl: %r" % ctrl())
        q, lines = fight()
        p += q
        if "Faerie Fire" in main() or "Rake, Claw" not in main():
            p.append("a hidden player gets the mob chain: %r" % main())
        cplus = [l for l in lines if "|C+|" in l]
        if not cplus or not cplus[-1].endswith("|C+|player|45|normal|cat|p|?RAGE"):
            p.append("the fight line: %r" % cplus[-1:])
        if not [l for l in lines if l.endswith("|K|pvp|secret|none|RAGE")]:
            p.append("what the client shows of the player is not logged: %r" % [l for l in lines if "|K|" in l])
        # jumped with no target: still the PvP chain
        lua.execute("STUB.targetName = nil")
        q, lines = fight()
        p += q
        if "Faerie Fire" in main() or "Rake, Claw" not in main():
            p.append("no target in a battleground: %r" % main())
        # a mob in the battleground (plainly not a player): the mob rules, the bleed loop behind
        lua.execute('STUB.targetName = "Guard" STUB.targetIsPlayer = false STUB.targetLevel = 40')
        q, lines = fight()
        p += q
        if "Faerie Fire" not in main() or "Rake" not in ctrl():
            p.append("a mob in a battleground: %r / %r" % (main(), ctrl()))
        # outside: a hidden answer counts as no, as before
        lua.execute('STUB.instance = nil STUB.targetIsPlayer = "secret" STUB.targetName = "Someone"')
        q, lines = fight()
        p += q
        if "Faerie Fire" not in main() or "Rake" not in ctrl():
            p.append("outside a battleground a hidden answer: %r / %r" % (main(), ctrl()))
        return p

    @S.test("pvp: a hidden class is told by its power - energy gets the Faerie Fire chain, rage STUN! at once and its name on the fight line; mana or a secret token change nothing")
    def _():
        p = []
        lua = new_lua()
        set_class(lua, "DRUID", 11, 40, druid_spells(40))
        lua.execute('STUB.buffs = { ["Mark of the Wild"] = true, ["Thorns"] = true } STUB.form = 3 STUB.inRange = {} '
                    'STUB.instance = "pvp" STUB.targetName = "Someone" STUB.targetLevel = 40 STUB.targetClass = "normal" STUB.targetIsPlayer = true')
        ns, errs = load_addon(lua)
        p += errs
        fire, tick = lua.eval("STUB.fire"), lua.eval("STUB.tick")
        for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
            p += lua_list(fire(e, "OneKeyDruid"))
        main = lambda: macro_attrs(lua).get("OneKeyDruidButton:macrotext", "")
        def fight(power):
            lua.execute("STUB.combat = false STUB.targetPower = %s" % power)
            q = lua_list(fire("PLAYER_REGEN_ENABLED")) + lua_list(fire("PLAYER_TARGET_CHANGED")) + lua_list(tick(4, 0.25))
            q += lua_list(fire("PLAYER_REGEN_DISABLED"))
            lua.execute("STUB.combat = true")
            q += lua_list(tick(2, 0.25))
            line = [str(v) for v in lua.eval("OneKeyDruidDB.lines").values() if "|C+|" in str(v)][-1]
            return q, line, str(ns.DruidAlert() or "") + str(ns.DruidHud() or "")
        q, line, hud = fight('"ENERGY"')
        p += q
        if not line.endswith("|cat|s|?ENERGY") or not main().split("Cat Form")[-1].lstrip(", ").startswith("Faerie Fire") and "Faerie Fire" not in main():
            p.append("energy: %r / %r" % (line, main()))
        q, line, hud = fight('"RAGE"')
        p += q
        if not line.endswith("|cat|p|?RAGE") or "Faerie Fire" in main() or "STUN" not in hud:
            p.append("rage: %r / %r / %r" % (line, main(), hud))
        for power in ('"MANA"', '"secret"'):
            q, line, hud = fight(power)
            p += q
            if not line.endswith("|cat|p|?") or "Faerie Fire" in main() or "STUN" in hud:
                p.append("%s: %r / %r / %r" % (power, line, main(), hud))
        # a known class is not second-guessed by the power
        lua.execute('STUB.targetClassFile = "MAGE"')
        q, line, hud = fight('"ENERGY"')
        p += q
        if "ENERGY" in line or line.split("|")[6] == "s":
            p.append("a known class: %r" % line)
        return p

    @S.test("druid: Shift in a fight is the stun and interrupt key - the bear, then Bash, nothing after it - and Alt the heal; out of combat both as before; the hints name the new keys; off, or before Bash, the old keys")
    def _():
        p = []
        lua = new_lua()
        nsl, _ = load_addon(lua, ["Logic.lua"])
        want = "/cast [combat,noform:1] Bear Form; [combat,harm,nodead] Bash\n/stopmacro [combat]\n/cancelform [form]\n/castsequence [nocombat,@player] reset=6 Healing Touch, Rejuvenation"
        for lvl in (14, 22, 40, 60):
            for mode in ("cat", "bear"):
                o = druid_macros(lua, nsl, lvl, mode)
                h = o.heal or ""
                if len(h) > 255:
                    p.append("level %d %s: Shift is %d characters" % (lvl, mode, len(h)))
                body = h.split("\n", 1)[1] if h.startswith("/stopmacro [form:") else h
                if not o.healStuns or not body.endswith(want.replace("Bear Form", "Dire Bear Form") if "Dire Bear Form" in body else want):
                    p.append("level %d %s: Shift is %r" % (lvl, mode, h))
                if "[combat,@player]" in h:
                    p.append("level %d %s: Shift still heals in a fight: %r" % (lvl, mode, h))
                c = o.cc or ""
                if "Bash" in c or "[combat,@player] reset=10 Rejuvenation" not in c or not c.startswith("/cancelform\n") or len(c) > 255:
                    p.append("level %d %s: Alt is not the heal of the fight: %r" % (lvl, mode, c))
                if "[nocombat,harm,nodead] Entangling Roots" not in c or "item:4536" not in c:
                    p.append("level %d %s: Alt out of combat lost the roots or the food: %r" % (lvl, mode, c))
        # /okd escape on keeps the old keys: its roots in a fight are on the old Shift
        nsl.Logic.DEFAULTS["escape"] = True
        esc = druid_macros(lua, nsl, 40, "bear")
        nsl.Logic.DEFAULTS["escape"] = False
        if esc.healStuns or "[combat,@player]" not in (esc.heal or "") or "Bash" not in (esc.cc or ""):
            p.append("escape on: %r / %r" % (esc.heal, esc.cc))
        # names too long for the fight's heal to fit on Alt: the form is not dropped in a fight
        long = lua.eval("""function(L, known)
            local N = {bear="Bear Form",bash="Bash",ht=("H"):rep(60),rejuv=("R"):rep(60),regrowth=("G"):rep(60),roots=("E"):rep(40),cat="Cat Form"}
            local cfg = {} for k, v in pairs(L.DEFAULTS) do cfg[k] = v end
            local o = L.BuildMacros({bear=true,bash=true,ht=true,rejuv=true,regrowth=true,roots=true}, N, {B=1}, "bear", cfg, {selfcast=true,food=4536,water=159})
            return o.cc
        end""")(nsl.Logic)
        if "[combat,@player]" not in long and not long.startswith("/cancelform [nocombat]"):
            p.append("long names: Alt only drops the form in a fight: %r" % long)
        # before Bash (level 14): the heal key as it was
        o = druid_macros(lua, nsl, 10, "bear")
        if o.healStuns or "[combat,@player]" not in (o.heal or "") or "Bash" in (o.heal or "") or "[combat,@player]" in (o.cc or ""):
            p.append("before Bash: %r" % o.heal)
        # the client side: hints and the label of the held key
        lua = new_lua()
        set_class(lua, "DRUID", 11, 40, druid_spells(40))
        lua.execute('STUB.buffs = { ["Mark of the Wild"] = true, ["Thorns"] = true } STUB.form = 1 STUB.inRange = {} '
                    'STUB.targetName = "Someone" STUB.targetLevel = 40 STUB.targetClass = "normal" STUB.targetIsPlayer = true STUB.targetClassFile = "WARRIOR"')
        ns, errs = load_addon(lua)
        p += errs
        fire, tick = lua.eval("STUB.fire"), lua.eval("STUB.tick")
        for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
            p += lua_list(fire(e, "OneKeyDruid"))
        p += lua_list(fire("PLAYER_TARGET_CHANGED")) + lua_list(tick(4, 0.25))
        heal = lambda: macro_attrs(lua).get("OneKeyDruidHeal:macrotext", "")
        if "[combat,harm,nodead] Bash" not in heal() or "/stopmacro [combat]" not in heal():
            p.append("the Shift button: %r" % heal())
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        lua.execute("STUB.combat = true")
        p += lua_list(tick(2, 0.25))
        hud = str(ns.DruidHud() or "") + str(ns.DruidAlert() or "")
        if "STUN! Shift+F: Bash" not in hud or "Alt+F: Bash" in hud:
            p.append("the stun hint does not name Shift+F: %r" % hud)
        alt = macro_attrs(lua).get("OneKeyDruidStop:macrotext", "")
        if "Bash" in alt or "[combat,@player]" not in alt:
            p.append("the Alt button is not the heal of the fight: %r" % alt)
        # /okd shiftstun off: the old key and the old hint
        lua.execute("STUB.combat = false")
        p += lua_list(fire("PLAYER_REGEN_ENABLED")) + lua_list(tick(2, 0.25))
        lua.execute('SlashCmdList["ONEKEYDRUID"]("shiftstun off")')
        p += lua_list(tick(4, 0.25))
        alt = macro_attrs(lua).get("OneKeyDruidStop:macrotext", "")
        if "Bash" in heal() or "[combat,@player]" not in heal() or "Bash" not in alt or "[combat,@player]" in alt:
            p.append("shiftstun off: %r / %r" % (heal(), alt))
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        lua.execute("STUB.combat = true")
        p += lua_list(tick(2, 0.25))
        hud = str(ns.DruidHud() or "") + str(ns.DruidAlert() or "")
        if "STUN! Alt+F: Bash" not in hud:
            p.append("shiftstun off, the hint: %r" % hud)
        return p

    def card_session(cls="DRUID", cid=11, level=40, spells=None, target=""):
        lua = new_lua()
        if cls == "DRUID":
            set_class(lua, cls, cid, level, spells or druid_spells(level))
        else:
            probe, _ = load_addon(new_lua(), ["Classes.lua"])
            set_class(lua, cls, cid, level, {v[1]: v[2] for v in probe.CLASSES[cls].spells.values()})
        lua.execute('STUB.buffs = {} STUB.form = 0 ' + target)
        ns, errs = load_addon(lua)
        fire, tick = lua.eval("STUB.fire"), lua.eval("STUB.tick")
        for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
            errs += lua_list(fire(e, "OneKeyDruid"))
        errs += lua_list(tick(4, 0.25))
        return lua, ns, errs, fire, tick

    def card_text(ns):
        return ns.PvPCard.shown or ""

    @S.test("pvp card: a hostile player's class picks the form, the steps and their keys")
    def _():
        p = []
        lua, ns, errs, fire, tick = card_session(target='STUB.targetName = "Someone" STUB.targetIsPlayer = true STUB.targetClassFile = "WARRIOR"')
        p += errs
        t = card_text(ns)
        for want in ("WARRIOR", "GO BEAR", "Shift+G", "Shift+F Bash"):
            if want not in t:
                p.append("warrior card lacks %r: %r" % (want, t))
        lua.execute('STUB.targetClassFile = "MAGE"')
        errs = lua_list(fire("PLAYER_TARGET_CHANGED"))
        p += errs
        t = card_text(ns)
        if "STAY CAT" not in t or "Polymorph" not in t or "GO BEAR" in t:
            p.append("mage card: %r" % t)
        lua, ns, errs, fire, tick = card_session("WARRIOR", 1, 40, target='STUB.targetName = "Someone" STUB.targetIsPlayer = true STUB.targetClassFile = "MAGE"')
        p += errs
        t = card_text(ns)
        if "MAGE" not in t or "In a fight, interrupt " not in t or "GO BEAR" in t:
            p.append("a warrior's card against a mage: %r" % t)
        return p

    @S.test("pvp card: in-fight keys say so; Grasp, Charge and Faerie Fire rows; an unbound key is not named")
    def _():
        p = []
        warrior = 'STUB.targetName = "Someone" STUB.targetIsPlayer = true STUB.targetClassFile = "WARRIOR"'
        lua, ns, errs, fire, tick = card_session(target=warrior)
        p += errs
        t = card_text(ns)
        if "Nature's Grasp" not in t or "In a fight, trouble" not in t:
            p.append("no Grasp row for a warrior: %r" % t)
        if "In a fight, stun" not in t and "In a fight, interrupt" not in t:
            p.append("Bash does not say it is for a fight: %r" % t)
        lua.execute('STUB.targetClassFile = "ROGUE"')
        p += lua_list(fire("PLAYER_TARGET_CHANGED"))
        if "Faerie Fire first" not in card_text(ns):
            p.append("no Faerie Fire row for a rogue: %r" % card_text(ns))
        lua.execute('STUB.targetClassFile = "WARRIOR" OneKeyDruidDB.sos = false')
        p += lua_list(fire("PLAYER_TARGET_CHANGED"))
        t = card_text(ns)
        if "+G" in t or "Ctrl+false" in t or "%s G " in t or ": G " in t or "Shift+F" not in t:
            p.append("an unbound key is named: %r" % t)
        lua, ns, errs, fire, tick = card_session(level=12, target=warrior)
        p += errs
        t = card_text(ns)
        if "from cat" in t or "Shift+G" not in t:
            p.append("a druid with no cat is told of one: %r" % t)
        lua, ns, errs, fire, tick = card_session("WARRIOR", 1, 40, target=warrior.replace('"WARRIOR"', '"MAGE"'))
        p += errs
        t = card_text(ns)
        if "In a fight, interrupt" not in t or not t.endswith(": Ctrl+G"):
            p.append("a warrior's interrupt row: %r" % t)
        return p

    @S.test("pvp card: only for a hostile player; in a fight it goes after eight seconds; off and a preview by command")
    def _():
        p = []
        lua, ns, errs, fire, tick = card_session(target='STUB.targetName = "Boar" STUB.targetClassFile = "WARRIOR"')
        p += errs
        if card_text(ns):
            p.append("a card for a mob")
        lua.execute('STUB.targetIsPlayer = true STUB.targetFriendly = true')
        p += lua_list(tick(2, 0.25))
        if card_text(ns):
            p.append("a card for a friendly player")
        lua.execute('STUB.targetFriendly = nil')
        p += lua_list(tick(2, 0.25))
        if not card_text(ns):
            p.append("no card for a hostile player")
        lua.execute('STUB.targetIsPlayer = "secret" STUB.targetClassFile = nil STUB.targetPower = "RAGE"')
        p += lua_list(tick(2, 0.25))
        if card_text(ns):
            p.append("a hidden player outside a battleground has a card")
        lua.execute('STUB.instance = "pvp"')
        p += lua_list(tick(2, 0.25))
        if "WARRIOR? (class hidden)" not in card_text(ns):
            p.append("a hidden class in a battleground: %r" % card_text(ns))
        lua.execute('STUB.instance = nil STUB.targetIsPlayer = true STUB.targetClassFile = "WARRIOR"')
        p += lua_list(tick(2, 0.25))
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        lua.execute("STUB.combat = true")
        p += lua_list(tick(20, 0.25))
        if not card_text(ns):
            p.append("the card went before its seconds")
        p += lua_list(tick(20, 0.25))
        if card_text(ns):
            p.append("the card stays on in a fight")
        lua.execute("STUB.combat = false")
        p += lua_list(fire("PLAYER_REGEN_ENABLED"))
        lua.eval("STUB.slash")("card off")
        p += lua_list(tick(2, 0.25))
        if card_text(ns):
            p.append("/okd card off leaves the card")
        lua.execute("STUB.targetName = nil STUB.targetIsPlayer = false")
        lua.eval("STUB.slash")("card warrior")
        p += lua_list(tick(2, 0.25))
        if "WARRIOR" not in card_text(ns):
            p.append("no preview by /okd card warrior")
        p += lua_list(tick(64, 0.25))
        if card_text(ns):
            p.append("the preview does not end")
        return p

    @S.test("an elite five or more levels below does not hold the key, and the hold names the difference with its sign")
    def _():
        p = []
        for cls, cid in (("DRUID", 11), ("WARRIOR", 1)):
            for level, want in ((34, None), (35, None), (36, "(elite -4)"), (40, "(elite +0)")):
                lua, ns, errs, fire, tick = card_session(cls, cid, 40, target='STUB.buffs = { ["Mark of the Wild"] = true, ["Thorns"] = true, ["Battle Shout"] = true } STUB.form = 3 STUB.targetName = "Ogre" STUB.targetClass = "elite" STUB.targetLevel = %d' % level)
                p += errs
                p += lua_list(fire("PLAYER_TARGET_CHANGED"))
                p += lua_list(tick(4, 0.25))
                held = [x for x in lua_list(lua.eval("STUB.shown")) if "DO NOT PULL" in x]
                if want is None and held:
                    p.append("%s: an elite of level %d still holds: %r" % (cls, level, held[-1]))
                if want and not any(want in x for x in held):
                    p.append("%s: an elite of level %d, want %s: %r" % (cls, level, want, held[-1:]))
        return p

    @S.test("druid: G with Nature's Grasp ready as the fight starts is Grasp first, in any form, then the potion once and the bear, no heal; on its cooldown, or with graspfirst off, the old key")
    def _():
        p = []
        lua = new_lua()
        nsl, _ = load_addon(lua, ["Logic.lua"])
        for lvl in (10, 22, 34, 40, 60):
            for mode in ("cat", "bear"):
                o = druid_macros(lua, nsl, lvl, mode)
                f = o.sosFirst or ""
                lines = f.split("\n")
                bear = "Dire Bear Form" if "Dire Bear Form" in f else "Bear Form"
                if lines[0] != "/castsequence [combat] reset=combat Nature's Grasp, null" or lines[-1] != "/cast [noform:1] " + bear:
                    p.append("level %d %s: %r" % (lvl, mode, f))
                if len(f) > 255 or "Rejuvenation" in f or "/cancelform" in f or "Healing Touch" in f:
                    p.append("level %d %s: a heal or a dropped form in the Grasp-first key, or too long: %r" % (lvl, mode, f))
                if "item:118" in f and (len(lines) != 3 or lines[1] != "/castsequence [combat] reset=combat item:118, null"):
                    p.append("level %d %s: the potion is not once, between Grasp and the bear: %r" % (lvl, mode, f))
                if "Nature's Grasp" not in (o.sosGrasp or "").split("\n")[-1]:
                    p.append("level %d %s: the old key lost Grasp as its last line: %r" % (lvl, mode, o.sosGrasp))
        # a caster keeps the old key (he was not asked)
        if druid_macros(lua, nsl, 34, "caster").sosFirst:
            p.append("a caster has the Grasp-first key")
        # the client side: which one a fight gets
        lua = new_lua()
        set_class(lua, "DRUID", 11, 34, druid_spells(34))
        lua.execute('STUB.buffs = { ["Mark of the Wild"] = true, ["Thorns"] = true } STUB.form = 3 STUB.inRange = {} '
                    'STUB.targetName = "Someone" STUB.targetLevel = 34 STUB.targetClass = "normal" STUB.targetIsPlayer = true')
        ns, errs = load_addon(lua)
        p += errs
        fire, tick = lua.eval("STUB.fire"), lua.eval("STUB.tick")
        for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
            p += lua_list(fire(e, "OneKeyDruid"))
        p += lua_list(fire("PLAYER_TARGET_CHANGED")) + lua_list(tick(4, 0.25))
        g = lambda: macro_attrs(lua).get("OneKeyDruidSOS:macrotext", "")
        def fight():
            q = lua_list(fire("PLAYER_REGEN_DISABLED"))
            lua.execute("STUB.combat = true")
            q += lua_list(tick(2, 0.25))
            text = g()
            lua.execute("STUB.combat = false")
            q += lua_list(fire("PLAYER_REGEN_ENABLED")) + lua_list(tick(2, 0.25))
            return q, text
        q, text = fight()
        p += q
        if not text.startswith("/castsequence [combat] reset=combat Nature's Grasp, null\n") or "Rejuvenation" in text or "Bear Form" not in text:
            p.append("Grasp ready: G is %r" % text)
        # the fight over: the heal key again at once, not the bear alone
        if g().startswith("/castsequence [combat] reset=combat Nature's Grasp") or "Rejuvenation" not in g():
            p.append("after the fight G is still the Grasp-first key: %r" % g())
        # Grasp cast by G as a cat: the screen says to press again for the bear
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        lua.execute("STUB.combat = true")
        p += lua_list(tick(1, 0.25))
        for down in (True, False):
            p += lua_list(lua.eval("STUB.click")("OneKeyDruidSOS", down))
        p += lua_list(lua.eval("STUB.castDone")(16689)) + lua_list(tick(2, 0.25))
        hud = str(ns.DruidAlert() or "") + str(ns.DruidHud() or "")
        if "GRASP IS UP: press G AGAIN for the bear" not in hud:
            p.append("a cat with Grasp up is not told to press G again: %r" % hud)
        lua.execute("STUB.combat = false")
        p += lua_list(fire("PLAYER_REGEN_ENABLED")) + lua_list(tick(62, 1))
        # cast a moment ago: on its cooldown as the next fight starts, so the old key (Grasp last)
        p += lua_list(lua.eval("STUB.castDone")(16689))
        q, text = fight()
        p += q
        if text.startswith("/castsequence [combat] reset=combat Nature's Grasp") or "Rejuvenation" not in text or "Nature's Grasp" not in text.split("\n")[-1]:
            p.append("Grasp on its cooldown: G is %r" % text)
        # a minute on it is first again
        p += lua_list(tick(62, 1))
        q, text = fight()
        p += q
        if not text.startswith("/castsequence [combat] reset=combat Nature's Grasp, null\n"):
            p.append("a minute later: G is %r" % text)
        lua.execute('SlashCmdList["ONEKEYDRUID"]("graspfirst off")')
        p += lua_list(tick(2, 0.25))
        q, text = fight()
        p += q
        if text.startswith("/castsequence [combat] reset=combat Nature's Grasp") or "Rejuvenation" not in text:
            p.append("graspfirst off: G is %r" % text)
        return p

    @S.test("secrets: a secret answer about yourself is never tested - AFK hidden in a battleground does not stop the time log; the scan catches a test before secret()")
    def _():
        p = []
        lua = new_lua()
        set_class(lua, "DRUID", 11, 40, druid_spells(40))
        lua.execute('STUB.buffs = { ["Mark of the Wild"] = true, ["Thorns"] = true } STUB.form = 3 STUB.inRange = {} STUB.instance = "pvp"')
        ns, errs = load_addon(lua)
        p += errs
        fire, tick = lua.eval("STUB.fire"), lua.eval("STUB.tick")
        for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
            p += lua_list(fire(e, "OneKeyDruid"))
        def afk_seconds(setup):
            lua.execute(setup)
            q = lua_list(tick(70, 1))
            b = [str(v) for v in lua.eval("OneKeyDruidDB.lines").values() if "|B|" in str(v)]
            return q, (int(b[-1].split("|")[8]) if b else None)
        q, hidden = afk_seconds('STUB.afk = "secret"')
        p += q
        if hidden != 0:
            p.append("a hidden AFK answer is counted as AFK or stops the log: %r" % hidden)
        q, plain = afk_seconds("STUB.afk = true")
        p += q
        if not plain or plain < 40:
            p.append("a plain AFK is not counted: %r" % plain)
        # the test client's secrets pass a boolean test, the game's do not: the scan is the gate
        sys.path.insert(0, os.path.join(ROOT, "security"))
        import scan
        def found(src):
            f = []
            scan.scan_lua("x.lua", src, f)
            return [x for x in f if x[2] == "R8"]
        bad = ['local afk = UnitIsAFK("player")\nif afk and not secret(afk) then x = 1 end',
               'if UnitIsDeadOrGhost("player") then x = 1 end',
               'local s = GetUnitSpeed and GetUnitSpeed("player") or 0',
               'x = (who and not secret(who)) and who or 1',
               'local g = UnitGUID("player")\nif not g or secret(g) then return end',
               'local i = GetShapeshiftForm and GetShapeshiftForm() or 0']
        good = ['local afk = UnitIsAFK("player")\nif not secret(afk) and afk then x = 1 end',
                'local d = UnitIsDeadOrGhost("player")\nif own.yes(UnitOnTaxi and UnitOnTaxi("player")) then x = 1 end']
        for src in bad:
            if not found(src):
                p.append("the scan misses: %r" % src)
        for src in good:
            if found(src):
                p.append("the scan complains about: %r" % src)
        return p

    @S.test("buffs: where a battleground hides auras the key gives a buff once, not for ever; a read or your own cast is remembered until death")
    def _():
        p = []
        lua = new_lua()
        spells = druid_spells(40)
        set_class(lua, "DRUID", 11, 40, spells)
        ids = {n: i for i, n in spells.items()}
        lua.execute('STUB.buffs = {} STUB.form = 3 STUB.instance = "pvp" STUB.targetName = nil')
        ns, errs = load_addon(lua)
        p += errs
        fire, tick = lua.eval("STUB.fire"), lua.eval("STUB.tick")
        for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
            p += lua_list(fire(e, "OneKeyDruid"))
        main = lambda: macro_attrs(lua).get("OneKeyDruidButton:macrotext", "")
        def look():
            return lua_list(fire("BAG_UPDATE_DELAYED")) + lua_list(tick(6, 0.25))
        def cast(spell, to):
            q = lua_list(fire("UNIT_SPELLCAST_SENT", "player", to, "c", ids[spell]))
            q += lua_list(fire("UNIT_SPELLCAST_SUCCEEDED", "player", "c", ids[spell]))
            return q + look()
        def offered(spell):
            return ("/cast [@player] " + spell) in main()
        p += look()
        if not offered("Mark of the Wild"):
            p.append("nothing known yet, the Mark once: %r" % main())
        p += cast("Mark of the Wild", "Friend-Realm")
        if not offered("Mark of the Wild"):
            p.append("a Mark sent to someone else counts as yours: %r" % main())
        p += cast("Mark of the Wild", "Tester")
        if not offered("Thorns"):
            p.append("after the Mark, Thorns: %r" % main())
        p += cast("Thorns", "")
        if offered("Thorns") or offered("Mark of the Wild"):
            p.append("both cast, the key still buffs: %r" % main())
        lua.execute("STUB.now = STUB.now + 560")
        p += look()
        if not offered("Thorns"):
            p.append("Thorns near its end is renewed: %r" % main())
        p += cast("Thorns", "Tester")
        p += lua_list(fire("PLAYER_DEAD"))
        p += look()
        if not offered("Mark of the Wild"):
            p.append("after death the Mark again: %r" % main())
        # read while readable, then hidden: still on
        lua.execute('STUB.instance = nil STUB.buffs = { ["Mark of the Wild"] = true, ["Thorns"] = true }')
        p += look()
        lua.execute('STUB.instance = "pvp" STUB.buffs = {}')
        p += look()
        if offered("Thorns") or offered("Mark of the Wild"):
            p.append("buffs read before the battleground are forgotten: %r" % main())
        # outside a battleground a missing aura is missing, unless the client says auras are secret
        lua.execute('STUB.instance = nil C_Secrets = { ShouldAurasBeSecret = function() return true end }')
        p += look()
        if offered("Thorns") or offered("Mark of the Wild"):
            p.append("secret auras read as missing: %r" % main())
        lua.execute("C_Secrets = nil")
        p += look()
        if not offered("Mark of the Wild"):
            p.append("readable and gone, not offered: %r" % main())
        return p

    @S.test("buffs: a buff the game keeps refusing is left alone; an unknown end is not for ever; a swapped armour is forgotten")
    def _():
        p = []
        lua = new_lua()
        spells = druid_spells(40)
        set_class(lua, "DRUID", 11, 40, spells)
        lua.execute('STUB.buffs = {} STUB.form = 0 STUB.instance = "pvp" STUB.targetName = nil')
        ns, errs = load_addon(lua)
        p += errs
        fire, tick, click = lua.eval("STUB.fire"), lua.eval("STUB.tick"), lua.eval("STUB.click")
        for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
            p += lua_list(fire(e, "OneKeyDruid"))
        main = lambda: macro_attrs(lua).get("OneKeyDruidButton:macrotext", "")
        def press(seconds):
            q = []
            for _ in range(int(seconds / 0.25)):
                q += lua_list(tick(1, 0.25))
                q += lua_list(click("OneKeyDruidButton", True)) + lua_list(click("OneKeyDruidButton", False))
            return q + lua_list(tick(4, 0.25))
        p += lua_list(tick(6, 0.25))
        p += press(1)
        if "Mark of the Wild" not in main():
            p.append("given up after a second: %r" % main())
        p += press(3)
        if "Mark of the Wild" in main() or "Thorns" not in main():
            p.append("a refused Mark stays on the key: %r" % main())
        p += press(4)
        if "Thorns" in main():
            p.append("a refused Thorns stays on the key: %r" % main())
        au = ns.Auras
        lua.execute('STUB.now = STUB.now + 400 STUB.buffs = { ["Thorns"] = true }')
        lua.execute('C_UnitAuras.GetAuraDataBySpellName = function(u, n) if STUB.buffs[n] then return { name = n, expirationTime = "x" } end end')
        au.Read("Thorns")
        lua.execute("STUB.buffs = {} STUB.now = STUB.now + 601")
        if au.Read("Thorns") is True or (isinstance(au.Read("Thorns"), tuple) and au.Read("Thorns")[0]):
            p.append("an unknown end is remembered for ever")
        au.Read("Frost Armor")
        au.Read("Ice Armor")
        ids = {"Frost Armor": 900001, "Ice Armor": 900002}
        for n, i in ids.items():
            lua.execute('STUB.names[%d] = "%s"' % (i, n))
            p += lua_list(fire("UNIT_SPELLCAST_SUCCEEDED", "player", "c", i))
        old = au.Read("Frost Armor")
        if (old[0] if isinstance(old, tuple) else old):
            p.append("the armour swapped away is still on")
        return p

    @S.test("pvp: in a battleground the other classes too keep the PvP chain on a hidden player, with no target, and do not hold the key")
    def _():
        p = []
        lua, ns, errs, fire, tick = class_session("ROGUE", 4, 30, setup='STUB.instance = "pvp" STUB.targetName = "Someone" STUB.targetLevel = 45 STUB.targetClass = "normal" STUB.targetIsPlayer = "secret"')
        p += errs
        main = lambda: macro_attrs(lua).get("OneKeyMain:macrotext", "")
        def look():
            q = lua_list(fire("PLAYER_TARGET_CHANGED"))
            return q + lua_list(tick(4, 0.25))
        p += look()
        chain = str(ns.OneKeyMacros.pvp or "")
        if not chain or main() != chain:
            p.append("a hidden player: %r, hud %r" % (main(), ns.OneKeyHud and ns.OneKeyHud()))
        lua.execute("STUB.targetName = nil")
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        lua.execute("STUB.combat = true")
        if main() != chain:
            p.append("no target, jumped: %r" % main())
        lua.execute("STUB.combat = false")
        p += lua_list(fire("PLAYER_REGEN_ENABLED"))
        lua.execute('STUB.instance = nil STUB.targetName = "Someone"')
        p += look()
        if main() == chain:
            p.append("outside a battleground a hidden answer gets the PvP chain")
        return p

    @S.test("pvp: diminishing returns - a second stun on the target is named as half, a third not at all; a new target starts over; the paladin is told STUN! Alt+F")
    def _():
        p = []
        lua = new_lua()
        set_class(lua, "DRUID", 11, 40, druid_spells(40))
        lua.execute('STUB.buffs = { ["Mark of the Wild"] = true, ["Thorns"] = true } STUB.form = 1 STUB.inRange = {} '
                    'STUB.targetName = "Someone" STUB.targetLevel = 40 STUB.targetClass = "normal" STUB.targetIsPlayer = true STUB.targetClassFile = "WARRIOR"')
        ns, errs = load_addon(lua)
        p += errs
        fire, tick = lua.eval("STUB.fire"), lua.eval("STUB.tick")
        for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
            p += lua_list(fire(e, "OneKeyDruid"))
        lua.eval("STUB.slash")("mode bear")
        p += lua_list(tick(4, 0.25))
        p += lua_list(fire("PLAYER_TARGET_CHANGED"))
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        lua.execute("STUB.combat = true")
        hud = lambda: str(ns.DruidHud() or "")
        p += lua_list(tick(4, 0.25))
        if "STUN! Shift+F: Bash (ready)" not in hud() or "half" in hud():
            p.append("no stun yet: %r" % hud())
        p += lua_list(lua.eval("STUB.castDone")(9005))  # Pounce: a stun
        p += lua_list(tick(28, 0.25))
        if "STUN! Shift+F: Bash (ready) - half (DR)" not in hud():
            p.append("after Pounce Bash is not named as half: %r" % hud())
        DR = ns.TargetCast.DR
        DR.Note("Pounce", lua.eval("STUB.now"))  # a second stun (not Bash: its minute would hide it)
        p += lua_list(tick(2, 0.25))
        if "STUN! Shift+F: Bash (ready) - a quarter (DR)" not in hud():
            p.append("after two stuns Bash is not named as a quarter: %r" % hud())
        DR.Note("Pounce", lua.eval("STUB.now"))  # a third: the next would not land
        p += lua_list(tick(2, 0.25))
        if "STUN!" in hud():
            p.append("a fourth stun is offered: %r" % hud())
        if DR.Level("stun", lua.eval("STUB.now"))[0] != 3:
            p.append("three stuns: level %r" % DR.Level("stun", lua.eval("STUB.now"))[0])
        p += lua_list(tick(84, 0.25))  # 21 s: full again
        if DR.Level("stun", lua.eval("STUB.now"))[0] != 0:
            p.append("21 s on the target is still on diminishing returns")
        p += lua_list(lua.eval("STUB.castDone")(5211))
        p += lua_list(fire("PLAYER_TARGET_CHANGED"))
        if DR.Level("stun", lua.eval("STUB.now"))[0] != 0:
            p.append("a new target starts with the last one's count")
        # a mob's spell of another kind: no count
        p += lua_list(lua.eval("STUB.castDone")(5185))
        if DR.Level("stun", lua.eval("STUB.now"))[0]:
            p.append("Healing Touch counted as a stun")
        # the paladin
        lua, ns, errs, fire, tick = class_session("PALADIN", 2, 40, setup='STUB.cooldown["Hammer of Justice"] = 60 STUB.targetName = "Someone" STUB.targetLevel = 40 STUB.targetIsPlayer = true STUB.targetClassFile = "MAGE" STUB.inRange = {}')
        p += errs
        p += lua_list(fire("PLAYER_TARGET_CHANGED"))
        p += in_combat(lua, fire, tick)
        a = lambda: str(ns.OneKeyAlert() or "")
        if "STUN! Alt+F: Hammer of Justice" not in a():
            p.append("paladin: no STUN! against a player: %r" % a())
        lua.execute("STUB.inRange = { [\"Hammer of Justice\"] = false }")
        p += lua_list(tick(2, 0.25))
        if "STUN!" in a():
            p.append("paladin: STUN! out of range: %r" % a())
        lua.execute("STUB.inRange = {}")
        p += lua_list(lua.eval("STUB.castDone")(853))
        p += lua_list(tick(2, 0.25))
        if "STUN!" in a():
            p.append("paladin: STUN! with Hammer on its cooldown: %r" % a())
        lua.execute('STUB.targetIsPlayer = false STUB.targetName = "Boar"')
        p += lua_list(tick(260, 0.25))
        if "STUN!" in a():
            p.append("paladin: STUN! against a mob: %r" % a())
        # a rogue: Kick on its cooldown, Gouge next; Gouge three times on this
        # target within 20 s: no key named for his cast
        lua, ns, errs, fire, tick = class_session("ROGUE", 4, 40, setup='STUB.cooldown.Kick = 10 STUB.targetName = "Someone" STUB.targetLevel = 40 STUB.targetIsPlayer = true STUB.targetClassFile = "MAGE"')
        p += errs
        p += lua_list(fire("PLAYER_TARGET_CHANGED"))
        p += in_combat(lua, fire, tick)
        p += lua_list(lua.eval("STUB.castDone")(1766))
        p += lua_list(fire("UNIT_SPELLCAST_START", "target", "x", 133))
        p += lua_list(tick(2, 0.25))
        if "Gouge" not in a():
            p.append("rogue: Kick cooling, Gouge is not named: %r" % a())
        for _ in range(3):
            ns.TargetCast.DR.Note("Gouge", lua.eval("STUB.now"))
        p += lua_list(tick(2, 0.25))
        if "Gouge" in a():
            p.append("rogue: Gouge named on a target immune to it: %r" % a())
        return p

    @S.test("pvp: another player's cast is shown by its name with the casts of his class worth an interrupt; STUN! past a pet, then go behind him")
    def _():
        p = []
        SEC = 'STUB.sec = STUB_secret() STUB.targetCast = { STUB.sec, STUB_secret(), STUB_secret() }'
        cases = (("DRUID", 11), ("MAGE", 8), ("WARRIOR", 1))
        for cls, cid in cases:
            if cls == "DRUID":
                lua = new_lua()
                spells = druid_spells(40)
                spells.update({16979: "Feral Charge (Bear)", 414924: "Feral Charge (Cat)"})
                set_class(lua, cls, cid, 40, spells)
                lua.execute('STUB.buffs = { ["Mark of the Wild"] = true, ["Thorns"] = true } STUB.form = 3')
                ns, errs = load_addon(lua)
                fire, tick = lua.eval("STUB.fire"), lua.eval("STUB.tick")
                for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
                    p += lua_list(fire(e, "OneKeyDruid"))
            else:
                lua, ns, errs, fire, tick = class_session(cls, cid, 40)
            p += errs
            lua.execute('STUB.names = STUB.names or {} STUB.names[118] = "Verwandlung"')
            TC = ns.TargetCast

            def cast(player="true", victim="MAGE", what=SEC):
                lua.execute('STUB.targetName = "Someone" STUB.targetLevel = 40 STUB.targetIsPlayer = %s STUB.targetClassFile = "%s" %s' % (player, victim, what))
                p.extend(lua_list(fire("UNIT_SPELLCAST_START", "target", "x", 133)))
                p.extend(lua_list(tick(2, 0.25)))

            p += lua_list(fire("PLAYER_TARGET_CHANGED"))
            cast()
            if TC.shown:
                p.append("%s: a cast is shown out of a fight" % cls)
            p += lua_list(fire("UNIT_SPELLCAST_STOP", "target", "x", 133))
            p += in_combat(lua, fire, tick)
            cast()
            if not TC.shown or TC.line != "interrupt Verwandlung, Pyroblast":
                p.append("%s: a mage casts, the screen says %r" % (cls, TC.line))
            elif not lua.eval("function(t) return rawequal(t._text, STUB.sec) end")(TC.box.spell):
                p.append("%s: the cast's own (secret) name is not on the screen" % cls)
            p += lua_list(fire("UNIT_SPELLCAST_STOP", "target", "x", 133))
            p += lua_list(tick(2, 0.25))
            if TC.shown:
                p.append("%s: the cast is over and still shown" % cls)
            cast(victim="PRIEST")
            if "Flash Heal" not in str(TC.line) or "Mind Control" not in str(TC.line):
                p.append("%s: a priest casts, the screen says %r" % (cls, TC.line))
            cast(victim="ROGUE")
            if not TC.shown or TC.line != "":
                p.append("%s: a rogue's cast (a bandage, a hearthstone) has a list: %r" % (cls, TC.line))
            for pl in ("false", '"secret"'):
                cast(player=pl)
                if TC.shown:
                    p.append("%s: a cast of a target that is no player (%s) is shown" % (cls, pl))
            # the fight ends in the middle of a cast
            cast()
            lua.execute("STUB.combat = false")
            p += lua_list(fire("PLAYER_REGEN_ENABLED"))
            p += lua_list(tick(2, 0.25))
            if TC.shown:
                p.append("%s: the fight is over and the cast is still shown" % cls)
            p += lua_list(fire("PLAYER_REGEN_DISABLED"))
            lua.execute("STUB.combat = true")
            # a long cast whose end is secret stays till it stops
            cast()
            p += lua_list(tick(20, 0.25))
            if not TC.shown:
                p.append("%s: a cast of five seconds is gone before its end" % cls)
            if TC.Y - 40 < 170 + 30:
                p.append("the cast's text lies on RUN AWAY")
            lua.eval("STUB.slash")("interrupt off")
            cast()
            if TC.shown:
                p.append("%s: /okd interrupt off still shows the cast" % cls)
            lua.eval("STUB.slash")("interrupt on")
            if cls != "DRUID":
                continue
            # a hunter and his pet: two enemies, and STUN! all the same
            p += lua_list(fire("UNIT_SPELLCAST_STOP", "target", "x", 133))
            lua.execute("""STUB.targetCast = nil STUB.targetIsPlayer = true STUB.targetClassFile = "HUNTER" STUB.form = 1 STUB.plates = 2
                C_NamePlate.GetNamePlates = function()
                  local t = {} for i = 1, STUB.plates do t[i] = { namePlateUnitToken = "nameplate" .. i } end return t end
                local ca = UnitCanAttack
                UnitCanAttack = function(a, b) if tostring(b):find("^nameplate") then return true end return ca(a, b) end
                UnitThreatSituation = function() return 3 end UnitAffectingCombat = function() return true end""")
            p += lua_list(tick(4, 0.25))
            hud = lambda: str(ns.DruidHud() or "")
            if "STUN! Shift+F: Bash" not in hud():
                p.append("a hunter with his pet: %r" % hud())
            lua.execute("STUB.plates = 3")
            p += lua_list(tick(4, 0.25))
            if "3 ENEMIES" not in hud():
                p.append("three enemies and no word to run: %r" % hud())
            lua.execute("STUB.plates = 1")
            p += lua_list(tick(4, 0.25))
            p += lua_list(lua.eval("STUB.castDone")(5211))
            p += lua_list(tick(2, 0.25))
            if "IF HE IS STUNNED: get behind him, or Alt+F heals" not in hud():
                p.append("after Bash: %r" % hud())
            p += lua_list(tick(16, 0.25))
            if "STUNNED" in hud():
                p.append("4 s after Bash still STUNNED: %r" % hud())
            for sid, what in ((414924, "the leap"), (9005, "Pounce")):
                lua.execute("STUB.form = 3")
                p += lua_list(lua.eval("STUB.castDone")(sid))
                p += lua_list(tick(2, 0.25))
                if "BEHIND HIM? Ctrl+F = Shred" not in hud():
                    p.append("after %s: %r" % (what, hud()))
                p += lua_list(fire("PLAYER_TARGET_CHANGED"))
                p += lua_list(tick(2, 0.25))
                if "BEHIND HIM" in hud():
                    p.append("another target and still BEHIND HIM: %r" % hud())
                p += lua_list(tick(14, 0.25))
                if "BEHIND HIM" in hud():
                    p.append("4 s after %s still BEHIND HIM: %r" % (what, hud()))
            lua.execute("STUB.targetIsPlayer = false")
            p += lua_list(lua.eval("STUB.castDone")(5211))
            p += lua_list(tick(2, 0.25))
            if "STUNNED" in hud():
                p.append("a mob after Bash: %r" % hud())
        # the name is secret: in the source it goes to the text and nowhere else
        src = open(os.path.join(ROOT, "OneKeyDruid", "Casting.lua"), encoding="utf-8").read()
        uses = [l.strip() for l in src.split("\n") if re.search(r"TC\.name|\bname\b", l.split("--")[0])]
        allowed = ("TC.name, TC.n = name, TC.n + 1", "if not pcall(box.spell.SetText, box.spell, TC.name)", "local TC = {", "local name", "if ok then name = v end",
                   "local ok, name = pcall(info,", "if ok and not secret(name) and name ~= nil then")
        for l in uses:
            if not l.startswith(allowed):
                p.append("Casting.lua uses the secret cast name: %r" % l)
        # the talent known, the cat's spell not found by its bracketed name:
        # the leap is on Ctrl+G all the same
        lua = new_lua()
        spells = druid_spells(27)
        spells[16979] = "Feral Charge (Bear)"
        set_class(lua, "DRUID", 11, 27, spells)
        lua.execute('STUB.buffs = {} STUB.form = 3 local f = C_Spell.GetSpellName C_Spell.GetSpellName = function(id) if id == 414924 then return "Feral Charge (Cat)" end return f(id) end')
        ns, errs = load_addon(lua)
        p += errs
        for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
            p += lua_list(lua.eval("STUB.fire")(e, "OneKeyDruid"))
        p += lua_list(lua.eval("STUB.tick")(4, 0.25))
        h = macro_attrs(lua).get("OneKeyDruidHide:macrotext", "")
        if "Feral Charge (Cat)()" not in h:
            p.append("the talent is known and the cat's leap is not on Ctrl+G: %r" % h)
        return p

    @S.test("interrupt: a caster's instant interrupt, stun or escape stops his own cast first, a spell with a cast time never")
    def _():
        p = []
        # the keys that must start with /stopcasting; and, on every key of
        # every class, nothing with a cast time behind one
        want = {"MAGE": (("sos", " [combat]"), ("free", " [harm,nodead]")), "PRIEST": (("cc", " [combat]"), ("hide", " [combat]")), "WARLOCK": (("hide", " [combat]"),),
                "HUNTER": (("hide", " [combat]"), ("sos", " [combat]")), "PALADIN": (("cc", " [harm,nodead]"), ("sos", " [combat]")), "SHAMAN": (("hide", " [combat]"),),
                "WARRIOR": (), "ROGUE": ()}
        ids = {"MAGE": 8, "PRIEST": 5, "WARLOCK": 9, "HUNTER": 3, "PALADIN": 2, "SHAMAN": 7, "WARRIOR": 1, "ROGUE": 4}
        slow = ("Polymorph", "Fear", "Frostbolt", "Fireball", "Shadow Bolt", "Immolate", "Drain Life", "Heal", "Holy Light",
                "Flash of Light", "Healing Wave", "Lightning Bolt", "Mind Blast", "Smite", "Mind Flay", "Aimed Shot")
        for cls, keys in want.items():
            lua, ns, errs, fire, tick = class_session(cls, ids[cls], 44)
            p += errs
            got = {k: str(ns.OneKeyMacros[k] or "") for k in ("fight", "heal", "cc", "behind", "sos", "free", "hide")}
            for k, cond in keys:
                if not got[k].startswith("/stopcasting%s\n/cast" % cond):
                    p.append("%s: %s does not stop the own cast first: %r" % (cls, k, got[k]))
            for k, t in got.items():
                if "/stopcasting" in t and k not in [x[0] for x in keys]:
                    p.append("%s: /stopcasting on %s: %r" % (cls, k, t))
                names = [n.strip() for l in t.split("\n") if l.startswith("/cast") for n in re.sub(r"\[[^]]*\]|reset=\S+|^/\w+", "", l).split(",")]
                if "/stopcasting" in t and [n for n in names if n in slow]:
                    p.append("%s: %s would stop its own cast on the next press: %r" % (cls, k, t))
                if len(t) > 255:
                    p.append("%s: %s is %d characters" % (cls, k, len(t)))
        # not learned: no key that only stops casts
        lua, ns, errs, fire, tick = class_session("MAGE", 8, 8, drop=("Counterspell", "Frost Nova", "Blink", "Mana Shield"))
        if "/stopcasting" in str(ns.OneKeyMacros.free or "") + str(ns.OneKeyMacros.sos or ""):
            p.append("a mage before Counterspell and Frost Nova has /stopcasting alone on a key")
        return p

    @S.test("druid: the cat's chain against cloth, the one for a mob that cannot bleed (learned from the meter), and no Bash without the rage")
    def _():
        p = []
        lua = new_lua()
        nsl, _e = load_addon(lua, ["Logic.lua"])
        for lvl in (24, 27, 36, 60):
            o = druid_macros(lua, nsl, lvl, "cat")
            c, d = str(o.pvpCloth or ""), str(o.fightDry or "")
            if not c.endswith("reset=target/combat Rake, Claw, Claw, Claw, Ferocious Bite") or "Rip" in c or "Cat Form" not in c or "!Maul" not in c or len(c) > 255:
                p.append("level %d: the chain against cloth is %r" % (lvl, c))
            if lvl >= 36 and ("[form:3,stealth] Pounce" not in c or "[form:3,nostealth]" not in c):
                p.append("level %d: the chain against cloth breaks our own stealth: %r" % (lvl, c))
            if "reset=target Faerie Fire (Feral)(), Claw, Claw, Claw, Claw, Ferocious Bite" not in d or "Rip" in d or "Rake" in d or len(d) > 255:
                p.append("level %d: F against a mob that cannot bleed is %r" % (lvl, d))
        if druid_macros(lua, nsl, 22, "cat").pvpCloth or druid_macros(lua, nsl, 22, "cat").fightDry or druid_macros(lua, nsl, 30, "bear").fightDry:
            p.append("a Bite chain before the Bite, or for the bear")
        lua = new_lua()
        set_class(lua, "DRUID", 11, 27, druid_spells(27))
        lua.execute('STUB.buffs = { ["Mark of the Wild"] = true, ["Thorns"] = true } STUB.form = 3 STUB.meter = true STUB.usable = {} '
                    'XP = 100 UnitXP = function() return XP end UnitXPMax = function() return 1000000 end')
        ns, errs = load_addon(lua)
        p += errs
        fire, tick = lua.eval("STUB.fire"), lua.eval("STUB.tick")
        for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
            p += lua_list(fire(e, "OneKeyDruid"))
        lua.eval("STUB.slash")("log on")
        main = lambda: macro_attrs(lua).get("OneKeyDruidButton:macrotext", "")
        letter = lambda: [l.split("|")[6] for l in lua_list(lua.eval("OneKeyDruidDB.lines")) if l.split("|")[1] == "C+"][-1]

        def fight(name, player="false", cls="WARRIOR", rip=None, meter=None, after=8, kill=True, lvl=26):
            """One fight; Rip `after` s before its end. Returns F's macro in it and the log's letter."""
            lua.execute('STUB.targetName = "%s" STUB.targetLevel = %d STUB.targetClass = "normal" STUB.targetIsPlayer = %s STUB.targetClassFile = "%s"' % (name, lvl, player, cls))
            lua.execute("STUB.meterSpells = " + ("{ { spellID = 1082, totalAmount = 500 }%s }" % (", { spellID = 1079, totalAmount = 90 }" if meter else "")))
            p.extend(lua_list(fire("PLAYER_TARGET_CHANGED")))
            p.extend(lua_list(tick(4, 0.25)))
            p.extend(lua_list(fire("PLAYER_REGEN_DISABLED")))
            lua.execute("STUB.combat = true")
            t, n = main(), letter()
            p.extend(lua_list(tick(4, 0.25)))
            if rip:
                p.extend(lua_list(lua.eval("STUB.castDone")(1079)))
            p.extend(lua_list(tick(after * 4, 0.25)))
            if kill:
                lua.execute("XP = XP + 100")
                p.extend(lua_list(fire("PLAYER_XP_UPDATE", "player")))
            lua.execute("STUB.combat = false")
            p.extend(lua_list(fire("PLAYER_REGEN_ENABLED")))
            p.extend(lua_list(tick(12, 0.25)))
            return t, n

        dry = "Claw, Claw, Claw, Claw, Ferocious Bite"
        for cls, want in (("MAGE", "c"), ("PRIEST", "c"), ("WARLOCK", "c"), ("WARRIOR", "p"), ("PALADIN", "p"), ("HUNTER", "p"), ("ROGUE", "s"), ("DRUID", "s")):
            t, n = fight("Someone", "true", cls, kill=False)
            if n != want or ("Rip" in t) == (want == "c"):
                p.append("%s: F holds %r, noted %r" % (cls, t, n))
        # learned after three clean fights in a row with a Rip that did nothing
        seen = [fight("Skeletal Horror", rip=True)[1] for _ in range(3)]
        t, n = fight("Skeletal Horror", rip=False)
        if "d" in seen or n != "d" or dry not in t:
            p.append("three Rips that did nothing: noted %r, then %r: %r" % (seen, n, t))
        # ten fights on, Rip is tried once more; nothing again: back to no bleeds
        later = [fight("Skeletal Horror")[1] for _ in range(10)]
        if later[:8] != ["d"] * 8 or "d" == later[-1]:
            p.append("the mob that cannot bleed is never tried again: %r" % later)
        fight("Skeletal Horror", rip=True)
        if fight("Skeletal Horror")[1] != "d":
            p.append("tried again and still no damage: F goes back to the bleeds")
        if fight("Boar")[1] == "d":
            p.append("another mob gets the chain without bleeds")
        # damage from Rip, a Rip just before the end, no kill: nothing learned
        for kw in (dict(rip=True, meter=True), dict(rip=True, after=3), dict(rip=True, kill=False), dict()):
            for _ in range(3):
                n = fight("Wolf", **kw)[1]
            if n == "d":
                p.append("%r taught that a wolf cannot bleed" % kw)
        # once, then a Rip that bled: forgotten
        fight("Bear Cub", rip=True); fight("Bear Cub", rip=True); fight("Bear Cub", rip=True, meter=True); fight("Bear Cub", rip=True)
        if fight("Bear Cub")[1] == "d":
            p.append("a mob that bled in between counts as one that cannot")
        # a player killed, with a Rip that did nothing: never in the list
        for _ in range(4):
            fight("Someone", "true", "WARRIOR", rip=True)
            fight("Hidden", '"secret"', rip=True)
        if "Hidden" in list(lua.eval("OneKeyDruidDB.dry").keys()) or "Hidden" in str(lua_list(lua.eval("OneKeyDruidDB.lines"))):
            p.append("a target that may be a player is stored by name")
        if "Someone" in str(list(lua.eval("OneKeyDruidDB.dry").keys())) or "player" in list(lua.eval("OneKeyDruidDB.dry").keys()):
            p.append("a player is in the list of mobs that cannot bleed")
        # Bash without the rage: Enrage first, and with Enrage used no Bash
        lua.execute('STUB.targetName = "Someone" STUB.targetIsPlayer = true STUB.targetClassFile = "WARRIOR" STUB.form = 1 STUB.usable = { Bash = false }')
        p += lua_list(fire("PLAYER_TARGET_CHANGED"))
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        lua.execute("STUB.combat = true")
        for casting in (False, True):
            p += lua_list(fire("UNIT_SPELLCAST_START" if casting else "UNIT_SPELLCAST_STOP", "target", "x", 133))
            p += lua_list(tick(2, 0.25))
            if "NO RAGE: Enrage, then Shift+F: Bash" not in str(ns.DruidHud() or ""):
                p.append("Bash without rage (casting %s): %r" % (casting, ns.DruidHud()))
        p += lua_list(lua.eval("STUB.castDone")(5229))
        p += lua_list(tick(2, 0.25))
        if "Bash" in str(ns.DruidHud() or ""):
            p.append("Enrage is used and Bash cannot be: %r" % ns.DruidHud())
        lua.execute("STUB.usable = {}")
        p += lua_list(tick(2, 0.25))
        if "CASTING! Shift+F: Bash" not in str(ns.DruidHud() or ""):
            p.append("with the rage there Bash is not named: %r" % ns.DruidHud())
        return p

    @S.test("pvp: the pull guard does not hold the key against another player (druid and the general engine), a skull and a mob still do")
    def _():
        p = []
        # the spell that shows F would attack
        cases = (("DRUID", 11, 25, "OneKeyDruidButton", "Rake"), ("WARRIOR", 1, 25, "OneKeyMain", "Rend"), ("ROGUE", 4, 25, "OneKeyMain", "Sinister Strike"))
        for cls, cid, lvl, btn, hit in cases:
            if cls == "DRUID":
                lua = new_lua()
                set_class(lua, cls, cid, lvl, druid_spells(lvl))
                lua.execute('STUB.buffs = { ["Mark of the Wild"] = true, ["Thorns"] = true } STUB.form = 3')
                ns, errs = load_addon(lua)
                fire, tick = lua.eval("STUB.fire"), lua.eval("STUB.tick")
                for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
                    p += lua_list(fire(e, "OneKeyDruid"))
            else:
                lua, ns, errs, fire, tick = class_session(cls, cid, lvl, setup='''
                    STUB.buffs = { ["Battle Shout"] = true, ["Arcane Intellect"] = true, ["Frost Armor"] = true, ["Ice Armor"] = true }''')
            p += errs
            for tl, player, held in ((28, "true", False), (30, "true", False), (28, "false", True), (-1, "true", True),
                                     (28, '"secret"', True), (25, "true", False)):
                lua.execute('STUB.targetName = "Someone" STUB.targetLevel = %d STUB.targetIsPlayer = %s STUB.targetClassFile = "MAGE"' % (tl, player))
                p += lua_list(fire("PLAYER_TARGET_CHANGED"))
                p += lua_list(tick(120, 0.25))  # past the pre-pull buff offers
                a = macro_attrs(lua)
                t = a.get(btn + ":macrotext", "")
                if (hit not in t) != held:
                    p.append("%s, target level %d, player %s: the key %s: %r" % (cls, tl, player, "is dead" if not held else "pulls", t))
                if cls == "WARRIOR" and tl == 28 and player == "true":
                    # the fight line: the class, never the name (0.51.0)
                    lua.eval("STUB.slash")("log on")
                    p += lua_list(fire("PLAYER_REGEN_DISABLED"))
                    line = [l for l in lua_list(lua.eval("OneKeyDruidDB.lines")) if l.split("|")[1] == "C+"][-1].split("|")
                    p += lua_list(fire("PLAYER_REGEN_ENABLED"))
                    if line[2] != "player" or line[6:] != ["p", "MAGE"]:
                        p.append("the warrior's fight line against a player is %r" % line)
                if cls == "DRUID" and (a.get("OneKeyDruidBehind:macrotext", "") == "") != held:
                    p.append("druid, target level %d, player %s: Ctrl+F held is not %s" % (tl, player, held))
        return p

    @S.test("druid: Feral Charge on Ctrl+G in a fight, named by the HUD by range and cooldown; G AGAIN when the form is off")
    def _():
        p = []
        lua = new_lua()
        nsl, _e = load_addon(lua, ["Logic.lua"])
        for mode in ("cat", "bear"):
            o = druid_macros(lua, nsl, 27, mode)
            want = ["/cancelform [form,nocombat]", "/cast [nocombat] Shadowmeld",
                    "/cast [combat,form:1,harm,nodead] Feral Charge; [combat,form:3,harm,nodead] Feral Charge - Cat; [combat,noform:1/3] Bear Form"]
            if str(o.hide or "").split("\n") != want or not o.hideCharge or not o.hideLeap:
                p.append("%s: Ctrl+G with Feral Charge is %r" % (mode, o.hide))
        if druid_macros(lua, nsl, 15, "bear").hideCharge or "Feral Charge" in str(druid_macros(lua, nsl, 15, "bear").hide):
            p.append("Feral Charge on Ctrl+G before it is learned")
        BEAR, CAT = "Feral Charge (Bear)", "Feral Charge (Cat)"  # as the client names them

        def session(names):
            spells = druid_spells(27)
            spells.update(names)
            lua = new_lua()
            set_class(lua, "DRUID", 11, 27, spells)
            lua.execute('STUB.buffs = { ["Mark of the Wild"] = true, ["Thorns"] = true } STUB.form = 3 STUB.inRange = {} STUB.usable = {} '
                        'STUB.targetName = "Someone" STUB.targetLevel = 28 STUB.targetClass = "normal" STUB.targetIsPlayer = true STUB.targetClassFile = "MAGE"')
            ns, errs = load_addon(lua)
            p.extend(errs)
            fire, tick = lua.eval("STUB.fire"), lua.eval("STUB.tick")
            for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
                p.extend(lua_list(fire(e, "OneKeyDruid")))
            lua.eval("STUB.slash")("log on")
            p.extend(lua_list(tick(6, 0.25)))
            p.extend(lua_list(fire("PLAYER_TARGET_CHANGED")))
            p.extend(lua_list(tick(2, 0.25)))
            return lua, ns, fire, tick

        # the bear's charge only: a cat goes bear first, and is not told to
        lua, ns, fire, tick = session({16979: BEAR})
        h = macro_attrs(lua).get("OneKeyDruidHide:macrotext", "")
        if not h.endswith("/cast [combat,form:1,harm,nodead] Feral Charge (Bear)(); [combat,noform:1] Bear Form"):
            p.append("without the cat's charge Ctrl+G is %r" % h)
        lua, ns, fire, tick = session({16979: BEAR, 414924: CAT})
        h = macro_attrs(lua).get("OneKeyDruidHide:macrotext", "")
        if "[combat,form:3,harm,nodead] Feral Charge (Cat)(); [combat,noform:1/3] Bear Form" not in h or len(h) > 255:
            p.append("with both charges Ctrl+G is %r" % h)
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        lua.execute("STUB.combat = true")
        # the log: the other player's class, never the name
        line = [l for l in lua_list(lua.eval("OneKeyDruidDB.lines")) if l.split("|")[1] == "C+"][-1].split("|")
        if line[2] != "player" or line[7:] != ["MAGE"]:
            p.append("the fight line against a player is %r" % line)

        def hud(bash, charge, form=1, cls="MAGE", casting=True, player="true", usable="true", rooted="false"):
            b = {True: "true", False: "false", None: "nil"}
            lua.execute('STUB.inRange = { Bash = %s, Claw = %s, ["%s"] = %s, ["%s"] = %s } STUB.form = %d STUB.targetClassFile = "%s" STUB.targetIsPlayer = %s '
                        'STUB.usable = { ["%s"] = %s } STUB.rooted = %s'
                        % (b[bash], b[bash], BEAR, b[charge], CAT, b[charge], form, cls, player, BEAR, usable, rooted))
            p.extend(lua_list(fire("UNIT_SPELLCAST_START" if casting else "UNIT_SPELLCAST_STOP", "target", "x", 133)))
            p.extend(lua_list(tick(2, 0.25)))
            return str(ns.DruidHud() or "")

        for args, want in (((False, True), "CASTING! Ctrl+G: " + BEAR), ((False, True, 3), "OUT OF REACH: Ctrl+G: " + CAT),
                           ((True, False), "CASTING! Shift+F: Bash"), ((None, None), "CASTING! Shift+F: Bash"),
                           ((None, None, 3), "CASTING! Shift+F twice: bear, then Bash"),
                           ((False, True, 1, "MAGE", False), "OUT OF REACH: Ctrl+G: " + BEAR),
                           ((False, True, 3, "MAGE", False), "OUT OF REACH: Ctrl+G: " + CAT),
                           ((True, False, 1, "WARRIOR", False), "STUN! Shift+F: Bash")):
            h = hud(*args)
            if want not in h:
                p.append("%r: the HUD says %r, not %r" % (args, h, want))
        for args, bad in (((False, False), "CASTING!"), ((False, False, 1, "WARRIOR", False), "STUN!"),
                          ((False, True, 1, "WARRIOR", False, "false"), "OUT OF REACH"), ((True, False, 1, "MAGE", False), "OUT OF REACH"),
                          ((False, True, 1, "MAGE", True, "true", "false"), "Feral Charge"),          # no rage
                          ((False, True, 1, "MAGE", True, "true", "true", "true"), "Feral Charge"),   # rooted
                          ((None, None, 3, "MAGE", False), "OUT OF REACH")):
            h = hud(*args)
            if bad in h:
                p.append("%r: the HUD says %r" % (args, h))
        # short of mana for the bear, a cat is not told to press Shift+F twice
        for casting, mark in ((True, "CASTING!"), (False, "STUN!")):
            args = (True, False, 3, "WARRIOR", casting)
            h = hud(*args)
            if mark + " Shift+F twice" not in h:
                p.append("cat with mana: %r" % h)
            lua.execute('STUB.usable = { ["Bear Form"] = false, ["Dire Bear Form"] = false }')
            p += lua_list(tick(2, 0.25))
            h = str(ns.DruidHud() or "")
            if mark + " Shift+F twice" in h:
                p.append("cat without mana for the bear: %r" % h)
        # a client that answers by id only (the name ends in a bracket)
        hud(False, None)
        lua.execute("STUB.inRange = { Bash = false, [16979] = true }")
        p += lua_list(tick(2, 0.25))
        if BEAR not in str(ns.DruidHud() or ""):
            p.append("the range answered by id only: %r" % ns.DruidHud())
        # the cooldowns, the bear's 15 s and the cat's 30 s, from the player's own casts
        for sid, form, name, early, late in ((16979, 1, BEAR, 52, 10), (414924, 3, CAT, 112, 10)):
            p += lua_list(lua.eval("STUB.castDone")(sid))
            if name in hud(False, True, form, "MAGE", False):
                p.append("%s named right after it was cast: %r" % (name, ns.DruidHud()))
            p += lua_list(tick(early, 0.25))
            if name in hud(False, True, form, "MAGE", False):
                p.append("%s named before its cooldown is over: %r" % (name, ns.DruidHud()))
            p += lua_list(tick(late, 0.25))
            if name not in hud(False, True, form, "MAGE", False):
                p.append("%s not named after its cooldown: %r" % (name, ns.DruidHud()))
        # G once from the cat: no form left, so say to press it again
        hud(None, None, 0, "MAGE", False)
        if "AGAIN" in str(ns.DruidHud()):
            p.append("G AGAIN without a press of G: %r" % ns.DruidHud())
        for down in (True, False):
            p += lua_list(lua.eval("STUB.click")("OneKeyDruidSOS", down))
        if "AGAIN" in hud(None, None, 0, "MAGE", False):
            p.append("G AGAIN after a press that took no form off: %r" % ns.DruidHud())
        lua.execute("STUB.form = 1")  # a bear stays a bear on G
        for down in (True, False):
            p += lua_list(lua.eval("STUB.click")("OneKeyDruidSOS", down))
        if "AGAIN" in hud(None, None, 0, "MAGE", False):
            p.append("G AGAIN after G as a bear: %r" % ns.DruidHud())
        lua.execute("STUB.form = 3")
        for down in (True, False):
            p += lua_list(lua.eval("STUB.click")("OneKeyDruidSOS", down))
        if "press G AGAIN for the bear" not in hud(None, None, 0, "MAGE", False):
            p.append("G took the form off and the HUD does not say to press it again: %r" % ns.DruidHud())
        if "AGAIN" in hud(None, None, 1, "MAGE", False):
            p.append("G AGAIN in bear form: %r" % ns.DruidHud())
        p += lua_list(tick(44, 0.25))
        if "AGAIN" in hud(None, None, 0, "MAGE", False):
            p.append("G AGAIN 11 s after the press: %r" % ns.DruidHud())
        # a mob's fight line keeps its old form
        lua.execute("STUB.combat = false STUB.form = 3")
        p += lua_list(fire("PLAYER_REGEN_ENABLED"))
        lua.execute('STUB.targetIsPlayer = false STUB.targetName = "Boar"')
        p += lua_list(fire("PLAYER_TARGET_CHANGED"))
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        line = [l for l in lua_list(lua.eval("OneKeyDruidDB.lines")) if l.split("|")[1] == "C+"][-1].split("|")
        if len(line) != 7:
            p.append("a mob's fight line grew: %r" % line)
        return p

    @S.test("pvp: every class has its chain against another player, chosen before the fight and when a player attacks first")
    def _():
        p = []
        # class, id, level, drop, must hold (in this order), must not hold
        cases = [
            ("MAGE", 8, 30, (), ["Frostbolt"], ["Fireball"]),
            ("WARRIOR", 1, 40, ("Bloodthirst",), ["Hamstring, null", "Rend, null", "Mortal Strike"], ["Heroic Strike"]),
            ("ROGUE", 4, 30, (), ["Sinister Strike, Sinister Strike, Sinister Strike, Kidney Shot", "Eviscerate, Gouge"],
             ["Slice and Dice", "Cheap Shot"]),
            ("ROGUE", 4, 20, ("Kidney Shot",), ["Sinister Strike, Eviscerate, Gouge"], ["Slice and Dice", "Kidney Shot"]),
            ("HUNTER", 3, 30, (), ["/petattack", "Concussive Shot, Serpent Sting, null", "!Auto Shot"], ["Hunter's Mark"]),
            ("PRIEST", 5, 30, (), ["Shadow Word: Pain, null", "Mind Flay"], ["Shoot", "Smite"]),
            ("WARLOCK", 9, 30, (), ["Corruption, Curse of Agony", "Shadow Bolt"], ["Shoot"]),
            ("PALADIN", 2, 18, ("Seal of Command",), ["reset=combat Seal of Righteousness, null", "Judgement, Holy Strike"],
             ["Crusader"]),
        ]
        main = None
        for cls, cid, lvl, drop, want, never in cases:
            lua, ns, errs, fire, tick = class_session(cls, cid, lvl, drop=drop, setup="STUB.wand = true")
            p += errs
            v = str(ns.OneKeyMacros.pvp or "")
            at = -1
            for w in want:
                i = v.find(w)
                if i <= at:
                    p.append("%s %d: the PvP chain lacks %r (or out of order): %r" % (cls, lvl, w, v))
                at = max(at, i)
            for n in never:
                if n in v:
                    p.append("%s %d: %r in the PvP chain: %r" % (cls, lvl, n, v))
            if "reset=target " in v:
                p.append("%s %d: a once-a-target line or chain does not start over with the next fight: %r" % (cls, lvl, v))
            if not v or len(v) > 255 or v == ns.OneKeyMacros.fight:
                p.append("%s %d: no PvP chain of its own, or over 255: %r" % (cls, lvl, v))
            # a mob attacks first: the usual fight; a player: the PvP chain, "p" in the log
            main = lambda: macro_attrs(lua).get("OneKeyMain:macrotext", "")
            for player in (False, True):
                lua.execute('STUB.targetName = "Boar" STUB.targetLevel = %d STUB.targetIsPlayer = %s' % (lvl, "true" if player else "false"))
                p += lua_list(fire("PLAYER_TARGET_CHANGED"))
                p += lua_list(fire("PLAYER_REGEN_DISABLED"))
                lua.execute("STUB.combat = true")
                p += lua_list(tick(2, 0.25))
                got = main()
                if player and got != v:
                    p.append("%s: a player attacked first and F is not the PvP chain: %r" % (cls, got))
                if not player and got == v:
                    p.append("%s: a mob attacked first and F is the PvP chain" % cls)
                cp = [l for l in lua_list(ns.OneKeyLog()) if "|C+|" in l][-1:]
                if player and not (cp and cp[0].endswith("|p") and "|player|" in cp[0]):
                    p.append("%s: the PvP fight is not noted with p: %r" % (cls, cp))
                if not player and cp and cp[0].endswith("|p"):
                    p.append("%s: a mob fight noted as PvP: %r" % (cls, cp))
                lua.execute("STUB.combat = false")
                p += lua_list(fire("PLAYER_REGEN_ENABLED"))
                p += lua_list(tick(2, 0.25))
        # before the fight, out of stealth, a player targeted: the chain and the HUD says PvP
        lua, ns, errs, fire, tick = class_session("ROGUE", 4, 30)
        p += errs
        lua.execute('STUB.targetName = "Someone" STUB.targetLevel = 30 STUB.targetIsPlayer = true STUB.shown = {}')
        p += lua_list(fire("PLAYER_TARGET_CHANGED"))
        p += lua_list(tick(4, 0.25))
        if macro_attrs(lua).get("OneKeyMain:macrotext", "") != ns.OneKeyMacros.pvp:
            p.append("rogue: a player targeted out of combat and F is not the PvP chain")
        if not any("(PvP)" in str(x) for x in lua_list(lua.eval("STUB.shown"))):
            p.append("rogue: the HUD does not say PvP: %r" % lua_list(lua.eval("STUB.shown"))[-3:])
        # in stealth the stun lock wins (the guides' opener against a player too)
        lua.execute("STUB.stealthed = true")
        p += lua_list(tick(4, 0.25))
        if macro_attrs(lua).get("OneKeyMain:macrotext", "") != ns.OneKeyMacros.fightStealth:
            p.append("rogue: in stealth against a player F is not the stun lock")
        # a mob's chain on the key, then a player in the target as the fight
        # starts (no look in between): the PvP chain; and the other way
        lua, ns, errs, fire, tick = class_session("WARRIOR", 1, 40, drop=("Bloodthirst",),
                                                  setup='STUB.buffs = { ["Battle Shout"] = true }')
        p += errs
        key = lambda: macro_attrs(lua).get("OneKeyMain:macrotext", "")
        for first, then, want in ((False, True, "pvp"), (True, False, "fight")):
            lua.execute('STUB.targetName = "Boar" STUB.targetLevel = 40 STUB.targetIsPlayer = %s' % ("true" if first else "false"))
            p += lua_list(fire("PLAYER_TARGET_CHANGED"))
            p += lua_list(tick(4, 0.25))
            lua.execute("STUB.targetIsPlayer = %s" % ("true" if then else "false"))
            p += lua_list(fire("PLAYER_REGEN_DISABLED"))
            lua.execute("STUB.combat = true")
            if key() != ns.OneKeyMacros[want]:
                p.append("warrior: the target became a %s as the fight began and F is not the %s chain: %r"
                         % ("player" if then else "mob", want, key()))
            lua.execute("STUB.combat = false")
            p += lua_list(fire("PLAYER_REGEN_ENABLED"))
        # the hunter: no PvP chain without Auto Shot (a long locale)
        probe, _ = load_addon(new_lua(), ["Classes.lua"])
        sp = {v[1]: v[2] for v in probe.CLASSES["HUNTER"].spells.values()}
        sp[75], sp[1978], sp[5116] = "Automatischer Schuss", "Schlangenbiss und noch viel mehr Text", "Erschütternder Schuss und Text"
        sp[3044], sp[19434] = "Arkaner Schuss mit langem Namen", "Gezielter Schuss mit langem Namen"
        lua = new_lua()
        set_class(lua, "HUNTER", 3, 30, sp)
        lua.execute("STUB.buffs = {}")
        ns, errs = load_addon(lua)
        p += errs
        for ev in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
            p += lua_list(lua.eval("STUB.fire")(ev, "OneKeyDruid"))
        p += lua_list(lua.eval("STUB.tick")(4, 0.25))
        v = ns.OneKeyMacros.pvp
        if v and ("Automatischer Schuss" not in str(v) or "Erschütternder Schuss" not in str(v) or len(str(v)) > 255):
            p.append("hunter, long locale: a PvP chain without Auto Shot or its slow: %r" % v)
        # the stun lock opened with F from stealth stays when the fight starts against a player
        lua, ns, errs, fire, tick = class_session("ROGUE", 4, 30)
        p += errs
        lua.execute('STUB.targetName = "Someone" STUB.targetLevel = 30 STUB.targetIsPlayer = true STUB.stealthed = true')
        p += lua_list(fire("PLAYER_TARGET_CHANGED"))
        p += lua_list(tick(4, 0.25))
        p += lua_list(lua.eval("STUB.click")("OneKeyMain", True))
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        lua.execute("STUB.combat = true")
        if macro_attrs(lua).get("OneKeyMain:macrotext", "") != ns.OneKeyMacros.fightStealth:
            p.append("rogue: the stun lock opened with F gave way to the open PvP chain")
        # the paladin: Righteousness, not the Crusader, before a pull on a player
        lua, ns, errs, fire, tick = class_session("PALADIN", 2, 18, drop=("Seal of Command",),
                                                  setup='STUB.buffs = { ["Retribution Aura"] = true, ["Blessing of Might"] = true }')
        p += errs
        for player, seal in ((True, "Seal of Righteousness"), (False, "Seal of the Crusader")):
            lua.execute('STUB.targetName = "X" STUB.targetLevel = 18 STUB.targetIsPlayer = %s' % ("true" if player else "false"))
            p += lua_list(fire("PLAYER_TARGET_CHANGED"))
            p += lua_list(tick(4, 0.25))
            got = macro_attrs(lua).get("OneKeyMain:macrotext", "")
            if seal not in got:
                p.append("paladin, player %s: F offers %r, not %s" % (player, got, seal))
        return p

    @S.test("priest: Shadow Word: Pain once, then the wand; Smite only with no wand; the wand stays with Shadowform")
    def _():
        p = []
        for wand in (True, False):
            lua, ns, errs, fire, tick = class_session("PRIEST", 5, 24, drop=("Shadowform",),
                                                      setup="STUB.wand = %s" % ("true" if wand else "false"))
            p += errs
            f = ns.OneKeyMacros.fight or ""
            acts = [l for l in f.split("\n") if l.startswith(("/cast", "/use"))]
            if not acts or "Shadow Word: Pain, null" not in acts[0]:
                p.append("wand=%s: Shadow Word: Pain not first, once: %r" % (wand, f))
            last = acts[-1] if acts else ""
            if wand and ("!Shoot" not in last or "Smite" in f or "Mind Flay" in f):
                p.append("with a wand the filler must be the wand: %r" % f)
            if not wand and ("Smite" not in f or "Shoot" in f):
                p.append("with no wand Smite is the filler: %r" % f)
            if f.count("Shoot") > 1:
                p.append("the wand twice: %r" % f)
            if "Mind Blast" in f:
                p.append("Mind Blast (a cooldown) is in the fight macro: %r" % f)
        # Shadowform changes nothing: out of mana a Mind Flay line would
        # leave the key with nothing it can cast
        lua, ns, errs, fire, tick = class_session("PRIEST", 5, 40, setup="STUB.wand = true")
        p += errs
        f = ns.OneKeyMacros.fight or ""
        if not f.endswith("!Shoot") or "Mind Flay" in f:
            p.append("with Shadowform the wand is not the last line of F: %r" % f)
        return p

    @S.test("priest: before the pull F shields, then opens with Mind Blast; in the fight the HUD names Ctrl+F when it is ready")
    def _():
        p = []
        lua, ns, errs, fire, tick = class_session(
            "PRIEST", 5, 24, drop=("Shadowform",),
            setup='STUB.wand = true STUB.buffs = { ["Power Word: Fortitude"] = true, ["Inner Fire"] = true } '
                  'STUB.targetName = "Murloc" STUB.targetLevel = 24')
        p += errs
        main = lambda: macro_attrs(lua).get("OneKeyMain:macrotext", "")
        if main() != "/cast [@player] Power Word: Shield":
            p.append("with an enemy picked F is not the shield first: %r" % main())
        # Weakened Soul: no shield, the opener
        lua.execute('STUB.names[6788] = "Weakened Soul" STUB.debuffs = { ["Weakened Soul"] = true }')
        p += lua_list(tick(2, 0.25))
        if "Power Word: Shield" in main():
            p.append("F asks for the shield under Weakened Soul: %r" % main())
        lua.execute('STUB.debuffs = {}')
        p += lua_list(tick(2, 0.25))
        lua.execute('STUB.buffs["Power Word: Shield"] = true')
        p += lua_list(tick(2, 0.25))
        if not main().endswith("/cast [harm,nodead] Mind Blast"):
            p.append("with the shield up F does not open with Mind Blast: %r" % main())
        # the opener is out of range: one try, then the fight macro
        p += lua_list(lua.eval("STUB.click")("OneKeyMain", True))
        p += lua_list(tick(12, 0.25))
        if "Shadow Word: Pain" not in main():
            p.append("a Mind Blast press that failed holds the key: %r" % main())
        # in the fight: Mind Blast is named when ready, not while it cools
        p += lua_list(fire("PLAYER_TARGET_CHANGED"))
        p += lua_list(lua.eval("STUB.castDone")(8092))
        p += in_combat(lua, fire, tick)
        if ns.OneKeyAlert():
            p.append("a Mind Blast hint while it is on cooldown: %r" % ns.OneKeyAlert())
        p += lua_list(tick(36, 0.25))
        a = ns.OneKeyAlert() or ""
        if "MIND BLAST" not in a or "Ctrl+F" not in a:
            p.append("no Mind Blast hint when it is ready: %r" % a)
        # level 6: Smite opens, no Mind Blast yet
        lua, ns, errs, fire, tick = class_session("PRIEST", 5, 6, drop=("Shadowform", "Mind Blast", "Mind Flay"),
                                                  setup="STUB.wand = true")
        p += errs
        lua.execute('STUB.buffs = { ["Power Word: Fortitude"] = true } STUB.targetName = "Wolf" STUB.targetLevel = 6')
        p += lua_list(tick(2, 0.25))
        if "Power Word: Shield" in macro_attrs(lua).get("OneKeyMain:macrotext", ""):
            p.append("level 6: F shields before the pull")
        f = ns.OneKeyMacros.fight or ""
        if "/cast [nocombat,harm,nodead] Smite" not in f:
            p.append("before Mind Blast Smite does not open: %r" % f)
        return p

    @S.test("try once: hammering the key, a key-up or another key do not hold or cancel what F offers before a fight")
    def _():
        p = []
        click, main = None, None
        def session(setup):
            lua, ns, errs, fire, tick = class_session("PRIEST", 5, 24, drop=("Shadowform",), setup=setup)
            return lua, errs, fire, tick, lua.eval("STUB.click"), (lambda: macro_attrs(lua).get("OneKeyMain:macrotext", ""))
        base = ('STUB.wand = true STUB.buffs = { ["Power Word: Fortitude"] = true, ["Inner Fire"] = true } '
                'STUB.targetName = "Murloc" STUB.targetLevel = 24')
        # the shield never comes (silenced): F pressed twice a second lets go of it
        lua, errs, fire, tick, click, main = session(base)
        p += errs
        if "Power Word: Shield" not in main():
            return p + ["no shield offered: %r" % main()]
        for i in range(8):
            p += lua_list(click("OneKeyMain", True))
            p += lua_list(click("OneKeyMain", False))
            p += lua_list(tick(2, 0.25))
        if "Power Word: Shield" in main():
            p.append("hammering the key holds the shield offer after 4 s: %r" % main())
        # a key-up alone is not a try, and neither is another key
        lua, errs, fire, tick, click, main = session(base)
        p += errs
        p += lua_list(click("OneKeyMain", False))
        p += lua_list(click("OneKeyAlt", True))
        p += lua_list(tick(16, 0.25))
        if "Power Word: Shield" not in main():
            p.append("a key-up or Alt+F took the shield offer away: %r" % main())
        # a buff given up on is not offered again for every new target
        lua, errs, fire, tick, click, main = session('STUB.wand = true STUB.targetName = "Murloc" STUB.targetLevel = 24')
        p += errs
        first = main()
        p += lua_list(click("OneKeyMain", True))
        p += lua_list(tick(12, 0.25))
        p += lua_list(fire("PLAYER_TARGET_CHANGED"))
        p += lua_list(tick(2, 0.25))
        if main() == first:
            p.append("a buff that failed comes back with every new target: %r" % first)
        # what the client says cannot be cast now is not offered at all
        lua, ns, errs, fire, tick = class_session("WARRIOR", 1, 20, drop=("Mortal Strike", "Bloodthirst"),
                                                  setup='STUB.targetName = "Boar" STUB.usable = { ["Battle Shout"] = false }')
        p += errs
        m = macro_attrs(lua).get("OneKeyMain:macrotext", "")
        if "Battle Shout" in m:
            p.append("a warrior with no rage is offered Battle Shout: %r" % m)
        return p

    @S.test("hints fail closed: a secret usable answer names no key, a secret cooldown is counted from the cast")
    def _():
        p = []
        lua, ns, errs, fire, tick = class_session("WARRIOR", 1, 30, drop=("Mortal Strike", "Bloodthirst"),
                                                  setup='STUB.targetName = "Boar" STUB.secretUsable = true')
        p += errs
        p += in_combat(lua, fire, tick)
        p += lua_list(tick(8, 0.25))
        if ns.OneKeyAlert():
            p.append("a hint from a secret answer: %r" % ns.OneKeyAlert())
        # priest: the cooldown is secret in a fight
        lua, ns, errs, fire, tick = class_session(
            "PRIEST", 5, 24, drop=("Shadowform",),
            setup='STUB.wand = true STUB.targetName = "Murloc" STUB.targetLevel = 24 STUB.secretCooldown = true')
        p += errs
        # the fight begins with the cooldowns already secret (a /reload in
        # combat): nothing was read, no cast was seen, so nothing is named
        lua.execute("STUB.combat = true")
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        p += lua_list(tick(8, 0.25))
        if ns.OneKeyAlert():
            p.append("Mind Blast named ready with nothing to read and no cast seen: %r" % ns.OneKeyAlert())
        p += lua_list(lua.eval("STUB.castDone")(8092))
        p += lua_list(tick(8, 0.25))
        if ns.OneKeyAlert():
            p.append("Mind Blast named ready 2 s after its cast: %r" % ns.OneKeyAlert())
        p += lua_list(tick(28, 0.25))
        if "MIND BLAST" not in (ns.OneKeyAlert() or ""):
            p.append("Mind Blast not named 9 s after its cast (counted from the cast): %r" % ns.OneKeyAlert())
        return p

    @S.test("hints: cooldowns read as the fight begins; the mage's hints name nothing from a value that was not read")
    def _():
        p = []
        # read plainly on the way into the fight: Mind Blast is ready
        lua, ns, errs, fire, tick = class_session(
            "PRIEST", 5, 24, drop=("Shadowform",),
            setup='STUB.wand = true STUB.targetName = "Murloc" STUB.targetLevel = 24 STUB.secretCooldown = true')
        p += errs
        p += in_combat(lua, fire, tick)
        if "MIND BLAST" not in (ns.OneKeyAlert() or ""):
            p.append("Mind Blast, read as ready when the fight began, is not named: %r" % ns.OneKeyAlert())
        # mage after a /reload in a fight: hit in melee, Frost Nova's cooldown unreadable
        lua, ns, errs, fire, tick = mage_session(20, ("icelance",))
        p += errs
        lua.execute("STUB.secretCooldown = true STUB.combat = true")
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        p += lua_list(fire("UNIT_COMBAT", "player", "WOUND", "", 30, 1))
        p += lua_list(tick(2, 0.25))
        if ns.OneKeyAlert():
            p.append("a Frost Nova hint from a cooldown nobody read: %r" % ns.OneKeyAlert())
        return p

    @S.test("try once: a press while mounted is no try; a buff given up on stays away after the fight")
    def _():
        p = []
        lua, ns, errs, fire, tick = class_session(
            "PRIEST", 5, 24, drop=("Shadowform",),
            setup='STUB.wand = true STUB.buffs = { ["Inner Fire"] = true } STUB.targetName = "Murloc" STUB.targetLevel = 24')
        p += errs
        click = lua.eval("STUB.click")
        main = lambda: macro_attrs(lua).get("OneKeyMain:macrotext", "")
        if "Power Word: Fortitude" not in main():
            return p + ["Fortitude not offered: %r" % main()]
        lua.execute("STUB.mounted = true")
        p += lua_list(tick(2, 0.25))
        p += lua_list(click("OneKeyMain", True))
        p += lua_list(tick(20, 0.25))
        lua.execute("STUB.mounted = false")
        p += lua_list(tick(2, 0.25))
        if "Power Word: Fortitude" not in main():
            p.append("a press while mounted counted as the try for Fortitude: %r" % main())
        # tried and failed: not offered again when the next fight has ended
        p += lua_list(click("OneKeyMain", True))
        p += lua_list(tick(12, 0.25))
        if "Power Word: Fortitude" in main():
            p.append("Fortitude still offered 3 s after its try: %r" % main())
        p += in_combat(lua, fire, tick)
        lua.execute("STUB.combat = false")
        p += lua_list(fire("PLAYER_REGEN_ENABLED"))
        p += lua_list(tick(4, 0.25))
        if "Power Word: Fortitude" in main():
            p.append("a buff given up on is back after one fight: %r" % main())
        return p

    @S.test("try once: a fight's presses are no try for a buff that was on the key when it began; G's hint waits for its sequence")
    def _():
        p = []
        lua, ns, errs, fire, tick = mage_session(10, drop=("water", "food"))
        p += errs
        lua.execute('STUB.buffs = { ["Frost Armor"] = true }')
        click = lua.eval("STUB.click")
        main = lambda: macro_attrs(lua).get("OneKeyMain:macrotext", "")
        p += lua_list(tick(2, 0.25))
        if "Arcane Intellect" not in main():
            return p + ["Arcane Intellect not offered: %r" % main()]
        # attacked first: six presses of F in the fight
        p += in_combat(lua, fire, tick)
        for i in range(6):
            p += lua_list(click("OneKeyMain", True))
            p += lua_list(tick(2, 0.25))
        # hit in melee, G never pressed: the hint names G and Frost Nova
        p += lua_list(fire("UNIT_COMBAT", "player", "WOUND", "", 30, 1))
        p += lua_list(tick(2, 0.25))
        if "IN MELEE: G " not in (ns.OneKeyAlert() or ""):
            p.append("no Frost Nova hint: %r" % ns.OneKeyAlert())
        # G pressed (Frost Nova cast), a new hit 10 s later with Nova read as ready
        # again by mistake: the hint must wait for the sequence's 25 s
        p += lua_list(click("OneKeySOS", True))
        lua.execute('STUB.cooldown["Frost Nova"] = 1')
        p += lua_list(lua.eval("STUB.castDone")(122))
        p += lua_list(tick(44, 0.25))
        p += lua_list(fire("UNIT_COMBAT", "player", "WOUND", "", 30, 1))
        p += lua_list(tick(2, 0.25))
        if "IN MELEE: G " in (ns.OneKeyAlert() or ""):
            p.append("the Frost Nova hint shows 11 s after a G press, while G's next press is not Frost Nova: %r" % ns.OneKeyAlert())
        lua.execute("STUB.combat = false")
        p += lua_list(fire("PLAYER_REGEN_ENABLED"))
        p += lua_list(tick(12, 0.25))
        if "Arcane Intellect" not in main():
            p.append("attacked first: the fight's presses took the Arcane Intellect offer away: %r" % main())
        return p

    @S.test("rogue: with a dagger Ctrl+F is Backstab, and after Gouge, Cheap Shot or Kidney Shot the big text says go behind it")
    def _():
        p = []
        for dagger, off in ((True, False), (False, False), (False, True)):
            lua, ns, errs, fire, tick = class_session("ROGUE", 4, 30, setup='STUB.targetName = "Boar" STUB.targetLevel = 30 STUB.targetClass = "normal" STUB.dagger = %s STUB.offDagger = %s' % ("true" if dagger else "false", "true" if off else "false"))
            p += errs
            ctrl = ns.OneKeyMacros.behind or ""
            if dagger and ("Backstab" not in ctrl or "Riposte" in ctrl or "Ambush" not in ctrl):
                p.append("with a dagger Ctrl+F is not Ambush and Backstab (without Riposte): %r" % ctrl)
            if not dagger and ("Backstab" in ctrl or "Ambush" in ctrl or "Riposte" not in ctrl):
                p.append("without a main-hand dagger (off hand %s) Ctrl+F has Backstab or Ambush, or lost Riposte: %r" % (off, ctrl))
            p += in_combat(lua, fire, tick)
            for sid, name in ((1776, "GOUGE"), (1833, "CHEAP SHOT"), (408, "KIDNEY SHOT")):
                p += lua_list(lua.eval("STUB.castDone")(sid))
                p += lua_list(tick(2, 0.25))
                a = ns.OneKeyAlert() or ""
                if dagger and not (a.startswith(name + "!") and "Ctrl+F" in a and "Backstab" in a):
                    p.append("after %s the big text does not send you behind: %r" % (name, a))
                if not dagger and "Backstab" in a:
                    p.append("without a dagger the big text names Backstab: %r" % a)
                p += lua_list(tick(16, 0.25))
                if "Backstab" in (ns.OneKeyAlert() or ""):
                    p.append("the go-behind text stays 6 s after %s" % name)
            if dagger:
                lua.eval("STUB.slash")("behind off")
                p += lua_list(lua.eval("STUB.castDone")(1776))
                p += lua_list(tick(2, 0.25))
                if "Backstab" in (ns.OneKeyAlert() or ""):
                    p.append("/okd behind off: the go-behind text still shows")
        return p

    @S.test("hud: combo points are shown in a fight (rogue, druid in cat form), not out of it")
    def _():
        p = []
        shown = lambda lua: [str(x) for x in lua_list(lua.eval("STUB.shown or {}"))]
        lua, ns, errs, fire, tick = class_session("ROGUE", 4, 30, setup='STUB.targetName = "Boar" STUB.targetLevel = 30 STUB.targetClass = "normal"')
        p += errs
        lua.execute("STUB.combo = 3")
        p += lua_list(tick(4, 0.25))
        if any("CP 3/5" in x for x in shown(lua)):
            p.append("rogue: combo points shown out of combat")
        p += in_combat(lua, fire, tick)
        p += lua_list(tick(4, 0.25))
        if not any("CP 3/5" in x for x in shown(lua)):
            p.append("rogue: no 'CP 3/5' on the HUD in a fight: %r" % shown(lua)[-5:])
        lua.execute("STUB.combo = STUB_secret()")
        p += lua_list(tick(4, 0.25))
        # druid in cat form
        lua = new_lua()
        set_class(lua, "DRUID", 11, 32, druid_spells(32))
        lua.execute('STUB.buffs = {} STUB.form = 3 STUB.targetName = "Wolf" STUB.targetLevel = 32 STUB.combo = 4')
        ns, errs = load_addon(lua)
        p += errs
        fire, tick = lua.eval("STUB.fire"), lua.eval("STUB.tick")
        for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
            p += lua_list(fire(e, "OneKeyDruid"))
        p += lua_list(tick(4, 0.25))
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        lua.execute("STUB.combat = true")
        p += lua_list(tick(6, 0.25))
        if not any("CP 4/5" in x for x in shown(lua)):
            p.append("druid: no 'CP 4/5' on the HUD in cat form in a fight: %r" % shown(lua)[-5:])
        return p

    @S.test("rogue: with no combo point and a key that casts nothing the HUD names Gouge")
    def _():
        p = []
        lua, ns, errs, fire, tick = class_session("ROGUE", 4, 30, setup='STUB.targetName = "Boar" STUB.usable = { Riposte = false } STUB.combo = 0')
        p += errs
        click = lua.eval("STUB.click")
        p += in_combat(lua, fire, tick)
        p += lua_list(lua.eval("STUB.castDone")(1752))
        for i in range(8):
            p += lua_list(click("OneKeyMain", True))
            p += lua_list(tick(2, 0.25))
        if ns.OneKeyAlert():
            p.append("a hint 4 s after the last cast: %r" % ns.OneKeyAlert())
        for i in range(8):
            p += lua_list(click("OneKeyMain", True))
            p += lua_list(tick(2, 0.25))
        a = ns.OneKeyAlert() or ""
        if "NO COMBO POINT" not in a or "Gouge" not in a or "Alt+F" not in a:
            p.append("no Gouge hint with no combo point and no cast for 8 s: %r" % a)
        # not while Gouge cannot be used, and not with no target
        lua.execute("STUB.usable.Gouge = false")
        p += lua_list(click("OneKeyMain", True))
        p += lua_list(tick(2, 0.25))
        if "NO COMBO POINT" in (ns.OneKeyAlert() or ""):
            p.append("the hint names Gouge while it cannot be used: %r" % ns.OneKeyAlert())
        lua.execute("STUB.usable.Gouge = true STUB.targetName = nil")
        p += lua_list(click("OneKeyMain", True))
        p += lua_list(tick(2, 0.25))
        if "NO COMBO POINT" in (ns.OneKeyAlert() or ""):
            p.append("the hint shows with no target: %r" % ns.OneKeyAlert())
        lua.execute('STUB.targetName = "Boar"')
        lua.execute("STUB.combo = 2")
        p += lua_list(click("OneKeyMain", True))
        p += lua_list(tick(2, 0.25))
        if "NO COMBO POINT" in (ns.OneKeyAlert() or ""):
            p.append("the hint stays with combo points: %r" % ns.OneKeyAlert())
        return p

    @S.test("rogue: Riposte on Ctrl+F in a fight, named after a parry")
    def _():
        p = []
        lua, ns, errs, fire, tick = class_session("ROGUE", 4, 30, setup='STUB.targetName = "Boar" STUB.usable = { Riposte = false }')
        p += errs
        b = ns.OneKeyMacros.behind or ""
        # no dagger in the main hand (0.41.0): no Ambush, Riposte out of stealth
        if b != "/cast [nostealth,harm,nodead] Riposte":
            p.append("without a dagger Ctrl+F is not Riposte out of stealth: %r" % b)
        p += in_combat(lua, fire, tick)
        if ns.OneKeyAlert():
            p.append("a Riposte hint before a parry: %r" % ns.OneKeyAlert())
        lua.execute("STUB.usable.Riposte = true")
        p += lua_list(tick(2, 0.25))
        a = ns.OneKeyAlert() or ""
        if "RIPOSTE" not in a or "Ctrl+F" not in a:
            p.append("no Riposte hint after a parry: %r" % a)
        return p

    @S.test("hunter: the cooldown shots are one last sequence; hawks from Summon Hawk; the macro keeps Auto Shot")
    def _():
        p = []
        for hawk in (False, True):
            lua, ns, errs, fire, tick = class_session("HUNTER", 3, 60, drop=() if hawk else ("Summon Hawk",))
            p += errs
            f = ns.OneKeyMacros.fight or ""
            lines = f.split("\n")
            want = "Summon Hawk, Aimed Shot, Summon Hawk, Arcane Shot" if hawk else "Aimed Shot, Arcane Shot"
            if not lines[-1].endswith("reset=target " + want):
                p.append("hawk=%s: the last line is not the shot sequence: %r" % (hawk, lines[-1]))
            for need in ("/petattack", "Hunter's Mark, Serpent Sting, Concussive Shot, null", "!Auto Shot"):
                if need not in f:
                    p.append("hawk=%s: %s fell out of F (%d chars)" % (hawk, need, len(f)))
            if len(f) > MACRO_LIMIT:
                p.append("hawk=%s: %d chars" % (hawk, len(f)))
        return p

    @S.test("hunter: the pull is Mark, Sting, Concussive Shot; Auto Shot above it; without Concussive while it cools")
    def _():
        p = []
        lua, ns, errs, fire, tick = class_session("HUNTER", 3, 8, drop=("Summon Hawk", "Aimed Shot"))
        p += errs
        main = lambda: macro_attrs(lua).get("OneKeyMain:macrotext", "")
        lua.execute('STUB.buffs["Aspect of the Hawk"] = true STUB.buffs["Aspect of the Monkey"] = true')
        lua.execute('STUB.targetName = "Wolf" STUB.targetLevel = 8 STUB.targetClass = "normal"')
        p += lua_list(tick(2, 0.25))
        lines = main().split("\n")
        pull = "/castsequence reset=target Hunter's Mark, Serpent Sting, Concussive Shot, null"
        if pull not in lines or "Arcane Shot" not in lines[-1] or lines.index(pull) >= len(lines) - 1:
            p.append("the pull, then the damage shot: %r" % main())
        elif not any("!Auto Shot" in l for l in lines[:lines.index(pull)]):
            p.append("Auto Shot is not above the pull: %r" % main())
        lua.execute('STUB.cds = { ["Concussive Shot"] = { start = STUB.now, dur = 12 } }')
        p += lua_list(tick(2, 0.25))
        if "Concussive" in main() or "Hunter's Mark, Serpent Sting, null" not in main():
            p.append("Concussive Shot cooling, still in the pull: %r" % main())
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        if "Concussive" in main():
            p.append("the fight starts, the cooling shot is back: %r" % main())
        lua.execute("STUB.combat = true")
        p += lua_list(tick(2, 0.25))
        lua.execute("STUB.combat = false STUB.cds = {}")
        p += lua_list(fire("PLAYER_REGEN_ENABLED")) + lua_list(tick(60, 0.25))
        if "Concussive Shot" not in main():
            p.append("ready again, not back in the pull: %r" % main())
        return p

    @S.test("paladin: aura, blessing and seal are kept up out of combat; F is Judgement and Holy Strike in one sequence")
    def _():
        p = []
        # no Seal of the Crusader (levels 1-5, or /okd crusader off): Righteousness
        lua, ns, errs, fire, tick = class_session("PALADIN", 2, 30, drop=("Seal of Command", "Seal of the Crusader"))
        p += errs
        main = lambda: macro_attrs(lua).get("OneKeyMain:macrotext", "")
        f = ns.OneKeyMacros.fight or ""
        if not f.endswith("reset=target Judgement, Holy Strike, Judgement, Holy Strike, Seal of Righteousness"):
            p.append("F is not Judgement, Holy Strike twice, then the seal: %r" % f)
        seen = []
        for name in ("Retribution Aura", "Blessing of Might", "Seal of Righteousness"):
            seen.append(main())
            if main() != "/cast [@player] " + name:
                p.append("F does not put %s up: %r" % (name, main()))
            lua.execute('STUB.buffs["%s"] = true' % name)
            p += lua_list(tick(2, 0.25))
        # the seal lasts 30 s: with 10 s left F puts it on again before the
        # pull (it would run out in the fight), with 25 s left it does not
        lua.execute('STUB.buffLeft = { ["Seal of Righteousness"] = 10 }')
        p += lua_list(tick(2, 0.25))
        # no enemy targeted (walking, looting): the key is not taken for it
        if main() == "/cast [@player] Seal of Righteousness":
            p.append("a seal with 10 s left takes the key with no enemy targeted: %r" % main())
        lua.execute('STUB.targetName = "Wolf" STUB.targetLevel = 30 STUB.targetClass = "normal"')
        p += lua_list(tick(2, 0.25))
        if main() != "/cast [@player] Seal of Righteousness":
            p.append("a seal with 10 s left is not put on again before the pull: %r" % main())
        # a press that does not take: tried again after 20 s, not 5 minutes
        p += lua_list(lua.eval("STUB.click")("OneKeyMain", True))
        p += lua_list(tick(20, 0.25))
        if main() == "/cast [@player] Seal of Righteousness":
            p.append("a seal press that did not take is offered again at once: %r" % main())
        p += lua_list(tick(80, 0.25))
        if main() != "/cast [@player] Seal of Righteousness":
            p.append("a seal press that did not take is not tried again after 20 s: %r" % main())
        lua.execute('STUB.buffLeft = { ["Seal of Righteousness"] = 25 }')
        p += lua_list(tick(2, 0.25))
        if main() == "/cast [@player] Seal of Righteousness":
            p.append("a seal with 25 s left is put on again: %r" % main())
        # attacked first with the seal on: the usual chain
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        if main() != f:
            p.append("attacked first with the seal on, F is not the usual chain: %r" % main())
        p += lua_list(fire("PLAYER_REGEN_ENABLED"))
        # attacked first with no seal: Judgement needs one, so the seal first
        lua.execute('STUB.buffs["Seal of Righteousness"] = nil STUB.buffLeft = nil')
        p += lua_list(tick(2, 0.25))
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        bare = main().split("\n")
        if len(bare) < 2 or not bare[-2].endswith("reset=combat Seal of Righteousness, null") \
                or not bare[-1].endswith("reset=target Judgement, Holy Strike, Judgement, Holy Strike, Seal of Righteousness"):
            p.append("attacked first with no seal, F does not put the seal on first (once a fight): %r" % main())
        p += lua_list(fire("PLAYER_REGEN_ENABLED"))
        # a long ride: the seal on when mounting runs out on the way, and a
        # mob knocks you off and attacks first
        lua.execute('STUB.buffs["Seal of Righteousness"] = true STUB.buffLeft = { ["Seal of Righteousness"] = 25 }')
        p += lua_list(tick(2, 0.25))
        lua.execute('STUB.mounted = true STUB.buffs["Seal of Righteousness"] = nil STUB.buffLeft = nil')
        p += lua_list(tick(4, 0.25))
        lua.execute('STUB.mounted = false')
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        if "reset=combat Seal of Righteousness, null" not in main():
            p.append("knocked off the mount with the seal run out, F does not put the seal on first: %r" % main())
        p += lua_list(fire("PLAYER_REGEN_ENABLED"))
        lua, ns, errs, fire, tick = class_session("PALADIN", 2, 40)
        p += errs
        f = ns.OneKeyMacros.fight or ""
        if not f.endswith("Holy Strike, Seal of Command"):
            p.append("with Seal of Command learned it is not the seal: %r" % f)
        # level 4: no Holy Strike yet
        lua, ns, errs, fire, tick = class_session("PALADIN", 2, 4, drop=("Seal of Command", "Holy Strike", "Retribution Aura", "Seal of the Crusader"))
        p += errs
        f = ns.OneKeyMacros.fight or ""
        if not f.endswith("reset=target Judgement, Judgement, Seal of Righteousness"):
            p.append("level 4: %r" % f)
        # a long locale: no room for the seal line, so the chain with the
        # seal first; never a chain that starts at Judgement with no seal
        probe, _ = load_addon(new_lua(), ["Classes.lua"])
        sp = {v[1]: v[2] for v in probe.CLASSES["PALADIN"].spells.values() if v[2] not in ("Seal of Command", "Seal of the Crusader")}
        seal = "Siegel der Rechtschaffenheit des Lichts Rang"
        sp[21084], sp[20271] = seal, "Richturteil des Lichts"
        lua = new_lua()
        set_class(lua, "PALADIN", 2, 30, sp)
        lua.execute("STUB.buffs = {}")
        ns, errs = load_addon(lua)
        p += errs
        for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
            p += lua_list(lua.eval("STUB.fire")(e, "OneKeyDruid"))
        p += lua_list(lua.eval("STUB.tick")(4, 0.25))
        b = str(ns.OneKeyMacros.fightBare or "")
        if len(b) > 255 or seal not in b or not ("reset=combat " + seal) in b and ("reset=target " + seal + ", Richturteil") not in b:
            p.append("long locale: the no-seal chain lost its seal or is too long: %r" % b)
        # levels 1-3: the seal alone, once a target (not on every press)
        lua, ns, errs, fire, tick = class_session("PALADIN", 2, 2, drop=("Seal of Command", "Holy Strike", "Retribution Aura", "Judgement", "Seal of the Crusader"))
        p += errs
        f = ns.OneKeyMacros.fight or ""
        if not f.endswith("reset=target Seal of Righteousness, null"):
            p.append("level 2: the seal is not cast once a target: %r" % f)
        return p

    @S.test("paladin: Seal of the Crusader before the pull, Judgement on it, then Righteousness; /okd crusader off skips it")
    def _():
        p = []
        lua, ns, errs, fire, tick = class_session("PALADIN", 2, 12, drop=("Seal of Command",),
                                                  setup='STUB.buffs = { ["Retribution Aura"] = true, ["Blessing of Might"] = true }')
        p += errs
        main = lambda: macro_attrs(lua).get("OneKeyMain:macrotext", "")
        M = ns.OneKeyMacros
        f = M.fight or ""
        lines = f.split("\n")
        # Judgement (of the Crusader) and Righteousness once a fight (an add
        # does not cast the seal again), then Holy Strike and Judgement with
        # Righteousness every two rounds (it lasts 30 s)
        if len(lines) < 2 or not lines[-2].endswith("reset=combat Judgement, Seal of Righteousness, null") \
                or not lines[-1].endswith("reset=target Holy Strike, Judgement, Holy Strike, Seal of Righteousness, Judgement") \
                or "Crusader" in f:
            p.append("F is not Judgement (of the Crusader), Righteousness, then Holy Strike and Judgement: %r" % f)
        if len(f) > MACRO_LIMIT:
            p.append("F: %d chars" % len(f))
        # between fights the Crusader seal (gone after every fight) does not take the key
        if "Crusader" in main():
            p.append("Seal of the Crusader takes the key with no enemy targeted: %r" % main())
        lua.execute('STUB.targetName = "Wolf" STUB.targetLevel = 12 STUB.targetClass = "normal"')
        p += lua_list(tick(2, 0.25))
        if main() != "/cast [@player] Seal of the Crusader":
            p.append("before the pull F is not Seal of the Crusader: %r" % main())
        lua.execute('STUB.buffs["Seal of the Crusader"] = true')
        p += lua_list(tick(2, 0.25))
        if main() != f:
            p.append("with the Crusader seal on F is not the chain: %r" % main())
        # after a fight Righteousness is on, the Crusader seal is not: a mob
        # that attacks first gets Righteousness once (no room for the
        # Crusader line too), then the chain
        lua.execute('STUB.buffs["Seal of the Crusader"] = nil STUB.buffs["Seal of Righteousness"] = true')
        p += lua_list(tick(2, 0.25))
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        bare = main().split("\n")
        if len(bare) < 2 or not bare[-2].endswith("reset=combat Seal of Righteousness, null") \
                or not bare[-1].endswith("reset=target Holy Strike, Judgement, Holy Strike, Seal of Righteousness, Judgement"):
            p.append("attacked first, F does not put the seal on once, then the chain: %r" % main())
        if len(main()) > MACRO_LIMIT:
            p.append("the no-seal F: %d chars" % len(main()))
        p += lua_list(fire("PLAYER_REGEN_ENABLED"))
        # /okd crusader off: Righteousness only, as before 0.46.5
        e = lua.eval("STUB.slash")("crusader off")
        p += lua_list(tick(2, 0.25))
        f = ns.OneKeyMacros.fight or ""
        if e or not f.endswith("reset=target Judgement, Holy Strike, Judgement, Holy Strike, Seal of Righteousness"):
            p.append("crusader off: F is not the Righteousness chain: %r %r" % (e, f))
        lua.execute('STUB.buffs["Seal of Righteousness"] = nil')
        p += lua_list(tick(2, 0.25))
        if main() != "/cast [@player] Seal of Righteousness":
            p.append("crusader off: the seal before the pull is not Righteousness: %r" % main())
        lua.eval("STUB.slash")("crusader on")
        p += lua_list(tick(2, 0.25))
        if "Crusader" not in main():
            p.append("crusader on: the Crusader seal does not come back: %r" % main())
        # Seal of Command learned: the Crusader seal is not used
        lua, ns, errs, fire, tick = class_session("PALADIN", 2, 40)
        p += errs
        f = ns.OneKeyMacros.fight or ""
        if "Crusader" in f or "Righteousness" in f or not f.endswith("Holy Strike, Seal of Command"):
            p.append("with Seal of Command one seal only: %r" % f)
        # a long locale: the no-seal F stays whole or falls back to the short chain
        probe, _ = load_addon(new_lua(), ["Classes.lua"])
        sp = {v[1]: v[2] for v in probe.CLASSES["PALADIN"].spells.values() if v[2] != "Seal of Command"}
        sp[21082], sp[21084], sp[20271] = "Siegel des Kreuzfahrers Rang", "Siegel der Rechtschaffenheit Rang", "Richturteil des Lichts"
        lua = new_lua()
        set_class(lua, "PALADIN", 2, 30, sp)
        lua.execute("STUB.buffs = {}")
        ns, errs = load_addon(lua)
        p += errs
        for ev in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
            p += lua_list(lua.eval("STUB.fire")(ev, "OneKeyDruid"))
        p += lua_list(lua.eval("STUB.tick")(4, 0.25))
        for name in ("fight", "fightBare"):
            t = str(ns.OneKeyMacros[name] or "")
            if len(t) > MACRO_LIMIT or "Siegel der Rechtschaffenheit Rang" not in t:
                p.append("long locale %s: %d chars %r" % (name, len(t), t))
        # the once-a-fight line or the short chain with the seal second, never
        # a chain that reaches Righteousness only at its fourth step
        t = str(ns.OneKeyMacros.fight or "")
        if "reset=combat " not in t and "reset=target Richturteil des Lichts, Siegel der Rechtschaffenheit Rang, " not in t:
            p.append("long locale: the fight lost the once-a-fight seal line with no short chain: %r" % t)
        # the PvP chain in the long locale: the seal once a fight, or the
        # short chain with the seal first; never Judgement first with no seal
        t = str(ns.OneKeyMacros.pvp or "")
        if len(t) > MACRO_LIMIT or ("reset=combat Siegel der Rechtschaffenheit Rang" not in t
                                    and "reset=target/combat Siegel der Rechtschaffenheit Rang, Richturteil" not in t):
            p.append("long locale: the PvP chain can start at Judgement with no seal: %r" % t)
        # Seal of Command between fights: kept up as before (no enemy targeted)
        lua, ns, errs, fire, tick = class_session("PALADIN", 2, 40,
                                                  setup='STUB.buffs = { ["Retribution Aura"] = true, ["Blessing of Might"] = true }')
        p += errs
        if macro_attrs(lua).get("OneKeyMain:macrotext", "") != "/cast [@player] Seal of Command":
            p.append("Seal of Command is not kept up between fights: %r" % macro_attrs(lua).get("OneKeyMain:macrotext", ""))
        return p

    @S.test("shaman: the weapon imbue out of combat (Windfury over Rockbiter); F is Flame Shock, Stormstrike, Earth Shock")
    def _():
        p = []
        lua, ns, errs, fire, tick = class_session("SHAMAN", 7, 30, setup='STUB.buffs = { ["Lightning Shield"] = true }')
        p += errs
        main = lambda: macro_attrs(lua).get("OneKeyMain:macrotext", "")
        if main() != "/cast Windfury Weapon":
            p.append("with no imbue F is not Windfury Weapon: %r" % main())
        # a press that does nothing (no weapon) does not hold the key
        p += lua_list(lua.eval("STUB.click")("OneKeyMain", True))
        p += lua_list(tick(12, 0.25))
        if "Windfury" in main():
            p.append("an imbue press that failed holds the key: %r" % main())
        lua, ns, errs, fire, tick = class_session("SHAMAN", 7, 20, drop=("Windfury Weapon", "Stormstrike"),
                                                  setup='STUB.buffs = { ["Lightning Shield"] = true }')
        p += errs
        if main() != "/cast Rockbiter Weapon":
            p.append("before Windfury F is not Rockbiter Weapon: %r" % main())
        lua.execute("STUB.imbue = true")
        p += lua_list(tick(2, 0.25))
        if "Weapon" in main():
            p.append("with an imbue on F still asks for one: %r" % main())
        f = ns.OneKeyMacros.fight or ""
        if not f.endswith("reset=target Flame Shock, Earth Shock"):
            p.append("level 20: F is not Flame Shock, Earth Shock: %r" % f)
        lua, ns, errs, fire, tick = class_session("SHAMAN", 7, 30)
        p += errs
        f = ns.OneKeyMacros.fight or ""
        if not f.endswith("reset=target Flame Shock, Stormstrike, Earth Shock") or "[nocombat,harm,nodead] Lightning Bolt" not in f:
            p.append("level 30: F is not the Lightning Bolt pull and Flame Shock, Stormstrike, Earth Shock: %r" % f)
        return p

    @S.test("log: every class writes the session log the analyzer reads (no player names)")
    def _():
        p = []
        probe, _ = load_addon(new_lua(), ["Classes.lua"])
        spells = {v[1]: v[2] for v in probe.CLASSES["WARLOCK"].spells.values()}
        lua = new_lua()
        set_class(lua, "WARLOCK", 9, 20, spells)
        lua.execute("STUB.buffs = {}")
        ns, errs = load_addon(lua)
        p += errs
        fire, tick, click = lua.eval("STUB.fire"), lua.eval("STUB.tick"), lua.eval("STUB.click")
        for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
            p += lua_list(fire(e, "OneKeyDruid"))
        p += lua_list(tick(4, 0.25))
        lua.execute('STUB.targetName = "Defias Pillager" STUB.targetLevel = 20')
        p += lua_list(fire("PLAYER_TARGET_CHANGED"))
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        lua.execute("STUB.combat = true")
        for _ in range(3):
            p += lua_list(click("OneKeyMain", True))
        p += lua_list(lua.eval("STUB.castDone")(172))
        p += lua_list(fire("UNIT_COMBAT", "player", "WOUND", "", 10, 1))
        p += lua_list(tick(8, 0.25))
        lua.execute("STUB.combat = false")
        p += lua_list(fire("PLAYER_REGEN_ENABLED"))
        p += lua_list(fire("PLAYER_LEVEL_UP", 21))
        lines = lua_list(ns.OneKeyLog())
        codes = [l.split("|")[1] for l in lines]
        for c in ("S", "T", "C+", "P", "A", "C-", "L"):
            if c not in codes:
                p.append("no %s line in %r" % (c, lines))
        ver = re.search(r"^## Version:\s*(\S+)", open(os.path.join(ADDON, "OneKeyDruid.toc"), encoding="utf-8").read(), re.M).group(1)
        if not any(l.split("|")[1] == "S" and l.endswith("|" + ver) for l in lines):
            p.append("the session line does not end with the addon version %s: %r" % (ver, lines[:2]))
        if "freeSlots(), VERSION)" not in open(os.path.join(ADDON, "Core.lua"), encoding="utf-8").read():
            p.append("the druid's session line does not end with the addon version")
        if not any(l.split("|")[1:3] == ["P", "fight"] and l.endswith("|3") for l in lines):
            p.append("three fight presses not one P line: %r" % lines)
        if not any(l.split("|")[1:3] == ["A", "Corruption"] for l in lines):
            p.append("the cast is not logged: %r" % lines)
        cm = [l for l in lines if "|C-|" in l]
        if cm and cm[0].split("|")[4] != "1":
            p.append("the hit is not counted: %r" % cm)
        # another player as the target: the name stays out
        lua.execute('STUB.targetIsPlayer = true STUB.targetName = "Someone"')
        p += lua_list(fire("PLAYER_TARGET_CHANGED"))
        if any("Someone" in l for l in lua_list(ns.OneKeyLog())):
            p.append("a player's name in the log")
        e = lua.eval("STUB.slash")("log off")
        if e or lua.eval("OneKeyDruidDB.log"):
            p.append("/okd log off: %r" % e)
        return p

    @S.test("release: a new version is published as a beta after every check; only release/STABLE makes it a release")
    def _():
        p = []
        wf = lambda n: open(os.path.join(ROOT, ".github", "workflows", n), encoding="utf-8").read()
        rel, pro, cf = wf("release.yml"), wf("promote.yml"), wf("curseforge.yml")
        # whole lines: a gate with "|| true", an "if:" or a changed call fails here
        must = {
            "release.yml": (rel, [
                "      - run: pip install --require-hashes -r tests/requirements.txt",
                "      - run: python3 -I tests/run_tests.py",
                "      - run: python3 -I tests/mutation_check.py",
                "      - run: python3 -I tests/fuzz_test.py --runs 500",
                "      - run: OKD_COVERAGE=1 python3 -I tests/run_tests.py --min-coverage 65",
                "      - run: python3 -I security/scan.py",
                "      - run: python3 -I tools/build.py --no-test",
                "    needs: plan",
                "    if: needs.plan.outputs.go == '1'",
                "    needs: [plan, release]",
                "    if: needs.plan.outputs.auto == '1'",
                "      prerelease: true",
                '          if gh api "repos/$GITHUB_REPOSITORY/git/ref/tags/v$v" >/dev/null 2>&1; then',
                '          test "$top" = "$v" || { echo "$v is below the published $top"; exit 1; }',
                '          grep -Fxq "## $v" CHANGELOG.md || { echo "CHANGELOG.md has no section for $v"; exit 1; }',
                '            gh release create "$TAG" $files --target "$GITHUB_SHA" --prerelease \\',
                '            gh release create "$TAG" $files --draft --title "OneKey Forever ${TAG#v}" \\',
                '    paths: ["OneKeyDruid/OneKeyDruid.toc"]',
            ]),
            "promote.yml": (pro, [
                '    paths: ["release/STABLE"]',
                "    needs: promote",
                "    if: needs.promote.outputs.done == '1'",
                "      prerelease: false",
                '          sha256sum -c "OneKeyForever-$v.zip.sha256"',
                '          grep -Fxq "## $v: enough for a release" release/FIELD.md || { echo "release/FIELD.md does not say that $v has enough play behind it"; exit 1; }',
                '          test "$top" = "$v" || { echo "$v is below the latest release $latest"; exit 1; }',
                """          test "$state" = "$(printf 'false\\ttrue')" || { echo "$tag is not a published pre-release"; exit 1; }""",
            ]),
        }
        for name, (text, lines_) in must.items():
            have = text.splitlines()
            for l in lines_:
                if l not in have:
                    p.append("%s: the line is gone or changed: %s" % (name, l.strip()))
            for l in have:
                u = l.strip()
                if u.startswith("#"):
                    continue
                if "continue-on-error" in u or "|| true" in u.replace("2>/dev/null | sed 's/^v//' || true", "") \
                        or "true ||" in u or u in ("if: false", "if: always()") or "set +e" in u:
                    p.append("%s: a check is switched off: %s" % (name, u))
        if rel.count("gh release create") != 2 or "prerelease: false" in rel or "--prerelease=false" in rel or "--latest" in rel:
            p.append("release.yml can make a full release")
        if rel.count("\n    if:") != 2 or pro.count("\n    if:") != 1 or rel.count("        if:") or pro.count("        if:"):
            p.append("a job or step condition was added or removed in release.yml or promote.yml")
        gate_at = [rel.find(l) for l in must["release.yml"][1][:7]]
        if sorted(gate_at) != gate_at or not gate_at[-1] < rel.find("gh release create"):
            p.append("release.yml: the checks do not all run, in order, before the release is made")
        if "build.py" in pro or "gh release create" in pro or "gh release upload" in pro:
            p.append("promote.yml builds or uploads: it may only turn the tested pre-release into a release")
        if '"beta" if os.environ.get("PRERELEASE") == "true" else "release"' not in cf:
            p.append("curseforge.yml: the release type no longer follows the pre-release flag")
        for name, text in (("release.yml", rel), ("promote.yml", pro), ("curseforge.yml", cf)):
            for l in text.splitlines():
                u = l.strip()
                if u.startswith(("- uses:", "uses:")) and not u.split("uses:")[1].strip().startswith("./") \
                        and not re.search(r"@[0-9a-f]{40}\b", u):
                    p.append("%s: an action is not pinned to a commit: %s" % (name, u))
            if "pull_request_target" in text or "persist-credentials: true" in text:
                p.append("%s: unsafe trigger or kept credentials" % name)
        stable = open(os.path.join(ROOT, "release", "STABLE"), encoding="utf-8").read().strip()
        if not re.match(r"^\d+\.\d+\.\d+$", stable):
            p.append("release/STABLE is not one version number: %r" % stable)
        return p

    @S.test("log analyser: the opening cast logged just before the fight line is no dead key")
    def _():
        import importlib.util
        spec = importlib.util.spec_from_file_location("analyze_log", os.path.join(ROOT, "tools", "analyze_log.py"))
        al = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(al)

        def dead(*lines):
            return al.dead_fights([l.split("|") for l in lines])[0]

        p = []
        if dead("1.0|A|Judgement", "1.0|C+|Boar|5|normal", "1.1|P|fight|20", "9.9|C-|8.9|70|4|1"):
            p.append("an opener before a short fight is counted as a dead key")
        if dead("1.0|A|Judgement", "1.0|C+|Boar|5|normal", "1.1|P|fight|20", "15.0|C-|14.0|70|4|1") != 1:
            p.append("a fight past Judgement's cooldown with no cast is not counted")
        if dead("1.0|A|Judgement", "5.0|C+|Boar|5|normal", "5.1|P|fight|20", "12.0|C-|7.0|70|4|1") != 1:
            p.append("a cast long before the fight excuses it")
        return p

    @S.test("log: the fight macro is written at a fight start, once per change")
    def _():
        lua, ns, errs, fire, tick = class_session("PALADIN", 2, 8, drop=("Seal of Command", "Seal of the Crusader"))
        p = list(errs)
        lua.eval("STUB.slash")("log on")
        lua.execute('STUB.targetName = "Boar" STUB.targetLevel = 8 STUB.targetClass = "normal"')
        p += lua_list(tick(4, 0.25))
        for _n in range(2):
            p += in_combat(lua, fire, tick)
            lua.execute("STUB.combat = false")
            p += lua_list(fire("PLAYER_REGEN_ENABLED"))
            p += lua_list(tick(4, 0.25))
        rows = [l for l in lua_list(lua.eval("OneKeyDruidDB.lines")) if "|F|" in l]
        if len(rows) != 1 or "Judgement" not in rows[0] or "\n" in rows[0]:
            p.append("the fight macro is not in the log exactly once, on one line: %r" % rows)
        return p

    @S.test("log analyser: damage by spell (Y), combo points per finisher, warnings (W)")
    def _():
        import importlib.util
        p = []
        spec = importlib.util.spec_from_file_location("analyze_log", os.path.join(ROOT, "tools", "analyze_log.py"))
        al = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(al)
        e = [l.split("|") for l in (
            "0.0|S|1|30|0|100|0|Duskwood|1|2|0.39.0", "1.0|C+|Wolf|30|normal|cat|A", "2.0|A|Rip|5",
            "3.0|A|Rip|4", "3.5|A|Ferocious Bite|5", "4.0|A|Claw", "5.0|W|afk alarm", "5.5|W|afk alarm",
            "6.0|C-|5|10|1|1", "7.5|M|900|100|0|1000", "7.5|Y|Claw=600|Rip=300", "20.0|Y|Claw=100|Melee=0",
        )]
        d = al.spell_damage(e)
        if not d or list(d)[0] != "Claw" or not d["Claw"].startswith("700 (70 %)") or not d["Rip"].startswith("300 (30 %)"):
            p.append("damage by spell: %r" % d)
        cp = al.finisher_cp(e)
        if cp != {"Rip": {4: 1, 5: 1}, "Ferocious Bite": {5: 1}}:
            p.append("combo points per finisher: %r" % cp)
        s = al.summary(e)
        if s["warnings"] != [("afk alarm", 2)]:
            p.append("warnings: %r" % s["warnings"])
        if al.spell_damage(e[:3]) is not None or al.finisher_cp(e[:2]) is not None:
            p.append("a session with no Y or finisher lines is not None")
        return p

    @S.test("log: the class of the target is written only for an enemy player - a friendly one (a buff target) is no PvP")
    def _():
        p = []
        for friendly, want in ((True, 5), (False, 6)):
            lua = new_lua()
            set_class(lua, "DRUID", 11, 32, druid_spells(32))
            lua.execute('STUB.buffs = { ["Mark of the Wild"] = true, ["Thorns"] = true } STUB.form = 3 STUB.targetName = "Someone" STUB.targetLevel = 32 '
                        'STUB.targetClass = "normal" STUB.targetIsPlayer = true STUB.targetClassFile = "ROGUE" STUB.targetFriendly = %s' % ("true" if friendly else "false"))
            ns, errs = load_addon(lua)
            p += errs
            fire, tick = lua.eval("STUB.fire"), lua.eval("STUB.tick")
            for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
                p += lua_list(fire(e, "OneKeyDruid"))
            lua.eval("STUB.slash")("log on")
            p += lua_list(tick(6, 0.25))
            p += lua_list(fire("PLAYER_TARGET_CHANGED"))
            p += lua_list(fire("PLAYER_REGEN_DISABLED"))
            rows = [l.split("|") for l in lua_list(lua.eval("OneKeyDruidDB.lines")) if "|C+|" in l]
            if len(rows) != 1 or len(rows[0]) - 2 != want:
                p.append("%s player target: the C+ line is %r" % ("friendly" if friendly else "enemy", rows))
            elif not friendly and rows[0][-1] != "ROGUE":
                p.append("an enemy rogue is not named on the C+ line: %r" % rows)
        return p

    @S.test("log: control suffered is written once as LC|kind|seconds, for the druid and for every other class; a secret value is not written")
    def _():
        p = []
        for cls, cid, setup in (("DRUID", 11, 'STUB.form = 3 STUB.buffs = { ["Mark of the Wild"] = true, ["Thorns"] = true }'),
                                ("WARRIOR", 1, "")):
            lua = new_lua()
            if cls == "DRUID":
                set_class(lua, cls, cid, 30, druid_spells(30))
            else:
                probe, _x = load_addon(new_lua(), ["Classes.lua"])
                set_class(lua, cls, cid, 30, {v[1]: v[2] for v in probe.CLASSES[cls].spells.values()})
            lua.execute(setup)
            ns, errs = load_addon(lua)
            p += errs
            fire, tick = lua.eval("STUB.fire"), lua.eval("STUB.tick")
            for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
                p += lua_list(fire(e, "OneKeyDruid"))
            p += lua_list(tick(2, 0.25))
            lua.execute('OneKeyDruidDB.log = true OneKeyDruidDB.lines = OneKeyDruidDB.lines or {}')
            lines = lambda: [l for l in lua_list(lua.eval("OneKeyDruidDB.lines")) if "|LC|" in l]
            # the log is started by a slash command or a login with it on: start it
            lua.eval("STUB.slash")("log on")
            p += lua_list(tick(1, 0.25))
            before = len(lines())
            lua.execute('STUB.control = { locType = "STUN", duration = 4, startTime = 10 }')
            p += lua_list(fire("LOSS_OF_CONTROL_ADDED"))
            p += lua_list(fire("LOSS_OF_CONTROL_ADDED"))  # the same effect reported again
            got = lines()[before:]
            if len(got) != 1 or not got[0].endswith("|LC|STUN|4.0"):
                p.append("%s: a stun is logged once as LC|STUN|4.0: %r" % (cls, got))
            lua.execute('STUB.control = { locType = "FEAR", startTime = 20 }')
            p += lua_list(fire("LOSS_OF_CONTROL_ADDED"))
            got = lines()[before:]
            if len(got) != 2 or not got[1].endswith("|LC|FEAR|?"):
                p.append("%s: no duration, it is a ?: %r" % (cls, got))
            lua.execute('STUB.control = { locType = STUB_secret(), duration = STUB_secret(), startTime = 30 }')
            p += lua_list(fire("LOSS_OF_CONTROL_ADDED"))
            if len(lines()[before:]) != 2:
                p.append("%s: a secret kind was written: %r" % (cls, lines()[before:]))
            lua.execute('STUB.control = { locType = "ROOT", duration = 3, startTime = STUB_secret() }')
            p += lua_list(fire("LOSS_OF_CONTROL_ADDED"))
            p += lua_list(fire("LOSS_OF_CONTROL_ADDED"))
            roots = [l for l in lines()[before:] if "|LC|ROOT|" in l]
            if len(roots) != 1:
                p.append("%s: a secret start time logs the same root again and again: %r" % (cls, roots))
        return p

    @S.test("log analyser: PvP fights (chain, wins, deaths, stuns and slows)")
    def _():
        import importlib.util
        p = []
        spec = importlib.util.spec_from_file_location("analyze_log", os.path.join(ROOT, "tools", "analyze_log.py"))
        al = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(al)
        e = [l.split("|") for l in (
            "0.0|S|1|30|0|100|0|Duskwood|1|2|0.47.0",
            "1.0|C+|player|30|normal||p", "2.0|A|Sinister Strike", "3.0|A|Kidney Shot", "4.0|A|Gouge",
            "5.0|LC|STUN|4.0", "9.0|C-|8|0|1|1",
            "20.0|C+|player|31|normal||s|MAGE", "21.0|A|Cheap Shot", "22.0|D+|player|31", "23.0|C-|3|0|4|1",
            "30.0|C+|Wolf|30|normal", "31.0|A|Gouge", "35.0|C-|5|10|1|1",
        )]
        v = al.pvp(e)
        want = {"fights": 2, "won_or_left": 1, "deaths": 1, "chains": {"p": 1, "s": 1}, "median_s": 5.5,
                "control": {"Kidney Shot": 1, "Gouge": 1, "Cheap Shot": 1}, "against": {"MAGE": 1},
                # REQ-117: the stun he took, and the seconds with no cast of his own
                # (fight 1: 4 -> 9 is 5 s of 11 s of PvP; fight 2 has no gap over 3 s)
                "cc_taken": {"STUN": (1, 4.0)}, "longest_gap_s": 5.0, "idle_share": 0.45}
        if v != want:
            p.append("pvp: %r" % v)
        if al.pvp(e[:1] + e[-3:]) is not None or al.summary(e)["pvp"] != want:
            p.append("a session with no PvP fight is not None, or the summary lacks it")
        return p

    @S.test("log analyser: a sequence stuck on one spell")
    def _():
        import importlib.util
        p = []
        spec = importlib.util.spec_from_file_location("analyze_log", os.path.join(ROOT, "tools", "analyze_log.py"))
        al = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(al)
        e = [l.split("|") for l in (
            "0.0|S|1|16|0|100|0|Darkshore|1|2|0.47.0",
            # 10.12.2026: Moonfire again and again on F, no bear form
            "1.0|C+|Thistle Bear|12|normal|none|e", "1.1|A|Moonfire", "1.2|P|fight|7", "2.5|A|Moonfire",
            "2.6|P|fight|5", "3.9|A|Moonfire", "4.0|P|fight|6", "9.0|C-|8|88|3|1",
            # the same three without F between (other keys, a cast logged twice): not counted
            "20.0|C+|Thistle Bear|12|normal|none|e", "20.1|A|Rip", "20.2|A|Rip", "20.3|A|Rip", "20.4|P|fight|3",
            "25.0|C-|5|88|1|1",
            # Wrath and Maul repeat by design
            "30.0|C+|Thistle Bear|12|normal|bear|", "30.5|A|Maul", "30.6|P|fight|5", "32.5|A|Maul", "32.6|P|fight|5",
            "34.5|A|Maul", "34.6|P|fight|5", "36.0|C-|6|88|2|1",
        )]
        v = al.stuck_fights(e)
        if v != {"Moonfire": 1}:
            p.append("stuck sequences: %r" % v)
        if al.summary(e)["stuck_sequence_fights"] != {"Moonfire": 1}:
            p.append("the summary lacks the stuck sequences")
        return p

    @S.test("log analyser: the cat's openings (Faerie Fire, first melee cast, casts with no key press)")
    def _():
        import importlib.util
        p = []
        spec = importlib.util.spec_from_file_location("analyze_log", os.path.join(ROOT, "tools", "analyze_log.py"))
        al = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(al)
        e = [l.split("|") for l in (
            "0.0|S|1|30|0|100|0|Duskwood|1|2|0.43.0",
            # fight 1: Faerie Fire cast just before the fight line, presses logged after the casts
            "10.0|A|Faerie Fire", "10.0|C+|Wolf|30|normal|cat|A", "10.1|P|fight|6", "12.5|A|Rake", "12.6|P|fight|6",
            "20.0|C-|10|10|1|1",
            # fight 2: Faerie Fire inside the fight; two Claws more than 3 s from a press
            "30.0|C+|Boar|30|normal|cat|A", "30.5|A|Faerie Fire", "30.6|P|fight|6", "34.0|A|Claw", "90.0|A|Claw",
            "95.0|C-|10|10|1|1",
            # fight 3: a bear fight, left out; fight 4: no Faerie Fire
            "100.0|C+|Bear|30|normal|bear|A", "101.0|A|Maul", "105.0|C-|5|10|1|1",
            "200.0|C+|Rat|30|normal|cat|A", "200.1|P|fight|6", "201.0|A|Claw", "205.0|C-|5|10|1|1",
        )]
        o = al.opening(e)
        if not o or o["cat_fights"] != 3 or o["faerie_fire_fights"] != 2:
            p.append("fights with Faerie Fire: %r" % o)
        if o and o["first_melee_cast_s"] != 2.5:
            p.append("first melee cast (median of 2.5, 4.0, 1.0): %r" % o["first_melee_cast_s"])
        if o and o["unkeyed_casts"] != "2 of 5":
            p.append("casts with no key press near them: %r" % o["unkeyed_casts"])
        if al.opening([x for x in e if x[1] != "C+" and x[1] != "C-"]) is not None:
            p.append("a session with no fight lines is not None")
        if al.summary(e)["opening"] != o:
            p.append("summary does not carry the opening")
        return p

    @S.test("release: the log analyser counts the play behind a version (stamped sessions only)")
    def _():
        import importlib.util, tempfile
        p = []
        spec = importlib.util.spec_from_file_location("analyze_log", os.path.join(ROOT, "tools", "analyze_log.py"))
        al = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(al)

        def log(cls, ver, fights, seconds, dead=0, deaths=0):
            s = "0.0|S|1|10|0|100|0|Elwynn|" + ("1|2" if cls == "DRUID" else cls) + ("|" + ver if ver else "")
            out, t = [s], 1.0
            for i in range(fights):
                out += ["%.1f|C+|Wolf|10|normal" % t, "%.1f|P|fight|6" % t]
                if i >= dead:
                    out.append("%.1f|A|Claw" % t)
                out.append("%.1f|C-|5|10|1|1" % (t + 5))
                t += 6
            out += ["%.1f|D+|Wolf|10" % t] * deaths
            out.append("%.1f|T|Wolf|10" % seconds)
            return 'OneKeyDruidDB = {\n["lines"] = {\n' + "".join('"%s",\n' % l for l in out) + '},\n["pos"] = {\n"CENTER",\n},\n}\n'

        def verdict(*logs):
            ss = []
            for text in logs:
                with tempfile.NamedTemporaryFile("w", suffix=".lua", delete=False, encoding="utf-8") as f:
                    f.write(text)
                ss += [al.summary(e) for e in al.sessions(f.name)]
                os.unlink(f.name)
            return al.field(ss, "9.9.9")

        d = log("DRUID", "9.9.9", 40, 3600)
        if verdict(d, d)["fights"] != 40:
            p.append("the same session from two files (the .bak) is counted twice")
        if verdict(d.replace('\n},\n["pos"]', '\n\t},\n["pos"]').replace('"CENTER"', '"99999|x|y"'))["minutes"] != 60:
            p.append("a string of another table is read as a log line")
        good = verdict(log("DRUID", "9.9.9", 40, 3600), log("MAGE", "9.9.9", 30, 2400))
        if good["missing"] or good["fights"] != 70 or good["minutes"] != 100:
            p.append("enough play is not enough: %r" % good)
        if not verdict(log("DRUID", "9.9.8", 40, 3600), log("MAGE", "", 30, 2400))["missing"] \
                or verdict(log("DRUID", "9.9.8", 40, 3600))["sessions"] != 0:
            p.append("sessions of another version, or with no stamp, are counted")
        if not any("another class" in m for m in verdict(log("DRUID", "9.9.9", 80, 7200))["missing"]):
            p.append("one class alone is enough")
        if not any("no cast" in m for m in verdict(log("DRUID", "9.9.9", 40, 3600, dead=5), log("MAGE", "9.9.9", 30, 2400))["missing"]):
            p.append("fights with the key pressed and no cast do not hold a release back")
        if not any("deaths" in m for m in verdict(log("DRUID", "9.9.9", 40, 3600, deaths=4), log("MAGE", "9.9.9", 30, 2400))["missing"]):
            p.append("four deaths in 100 minutes do not hold a release back")
        return p

    @S.test("ranks: a new rank replaces the old one on the bars, never in combat, only once")
    def _():
        p = []
        lua = new_lua()
        set_class(lua, "DRUID", 11, 20, druid_spells(20))
        lua.execute("""STUB.book = { {"Healing Touch", 1, 5185}, {"Healing Touch", 2, 5186}, {"Wrath", 1, 5176} }
                       STUB.bar = { [1] = 5185, [2] = 5176, [13] = 5185 }""")
        ns, errs = load_addon(lua)
        p += errs
        lua.execute("STUB.combat = true")
        p += lua_list(lua.eval("STUB.fire")("SPELLS_CHANGED"))
        if lua.eval("#STUB.placed") != 0:
            p.append("bars changed in combat")
        lua.execute("STUB.combat = false")
        p += lua_list(lua.eval("STUB.fire")("ADDON_LOADED", "OneKeyDruid"))
        p += lua_list(lua.eval("STUB.fire")("PLAYER_REGEN_ENABLED"))
        bar = lua.eval("STUB.bar")
        if bar[1] != 5186 or bar[13] != 5186:
            p.append("Healing Touch not moved to rank 2: %s, %s" % (bar[1], bar[13]))
        if bar[2] != 5176:
            p.append("Wrath changed although it has one rank")
        if lua.eval("STUB.cursor"):
            p.append("cursor left holding a spell")
        # the player puts rank 1 back on purpose: it stays
        lua.execute("STUB.bar[1] = 5185")
        p += lua_list(lua.eval("STUB.fire")("SPELLS_CHANGED"))
        if lua.eval("STUB.bar")[1] != 5185:
            p.append("a rank put back on purpose was replaced again")
        for v in lua_list(lua.eval("STUB.violations")):
            p.append("taint: " + v)
        return p

    @S.test("ranks: a new rank starts every /castsequence afresh")
    def _():
        p = []
        lua = new_lua()
        nsl, errs = load_addon(lua, ["Logic.lua"])
        p += errs
        R2 = nsl.Logic.Respace
        R = lambda *a: (lambda v: v[0] if isinstance(v, tuple) else v)(R2(*a))
        ranks = lua.eval("{}")
        idOf = lua.eval("function(t) return function(n) return t[n] end end")(ranks)
        memo = lua.eval("{}")
        seq = "/castsequence [noform,combat] reset=target Rejuvenation, Moonfire, Bear Form, Bear Form"
        text = "/targetenemy [noharm][dead]\n/startattack\n" + seq + "\n/cast [form:1] !Maul"
        names = lambda t: [x.strip() for x in t.split("\n")[2].split("reset=target ", 1)[1].split(",")]
        if R("/cast Wrath", idOf, memo) != "/cast Wrath":
            p.append("a macro without a sequence changed")
        ranks["Moonfire"], ranks["Rejuvenation"] = 8924, 1430
        seen = [R(text, idOf, memo)]
        if seen[0] != text:
            p.append("the first time the text changed: %r" % seen[0])
        if R(text, idOf, memo) != text:
            p.append("the same ranks again changed the text")
        for mf, rej in ((8925, 1430), (8925, 2090), (8926, 2091)):
            ranks["Moonfire"], ranks["Rejuvenation"] = mf, rej
            t = R(text, idOf, memo)
            if t in seen:
                p.append("ranks %d/%d got a spacing the client has seen for other ranks: %r" % (mf, rej, t))
            if len(t) > len(text):
                p.append("the respaced text is longer")
            if names(t) != names(text):
                p.append("the sequence's spells changed: %r" % t)
            if [l for i, l in enumerate(t.split("\n")) if i != 2] != [l for i, l in enumerate(text.split("\n")) if i != 2]:
                p.append("a line other than the sequence changed")
            if R(text, idOf, memo) != t:
                p.append("the same ranks did not keep their spacing")
            seen.append(t)
        # the same line in another macro gets the same spacing
        other = seq + "\n/cast [form:1] Swipe"
        if R(other, idOf, memo).split("\n")[0] != seen[-1].split("\n")[2]:
            p.append("one sequence in two macros got two spacings")
        # a one-comma line has three spacings (", ", ",", ",  "): three ranks
        # get three texts, the fourth has none left and says so, and never
        # gets a spacing of other ranks back silently
        one, m2 = "/castsequence reset=target Moonfire, Bear Form", lua.eval("{}")
        got = []
        for r in range(3):
            ranks["Moonfire"] = 9000 + r
            t, stuck = R2(one, idOf, m2)
            if stuck or t in got:
                p.append("rank %d of a one-comma line: %r (stuck %r)" % (r, t, stuck))
            got.append(t)
        ranks["Moonfire"] = 9010
        t, stuck = R2(one, idOf, m2)
        if not stuck:
            p.append("a line with every spacing taken does not say so: %r" % t)
        # the longer spacing only while the macro stays within 255
        full = "/castsequence reset=target Moonfire, Bear Form\n/say " + "x" * (255 - 52)
        m3 = lua.eval("{}")
        for r in range(3):
            ranks["Moonfire"] = 9100 + r
            t, _ = R2(full, idOf, m3)
            if len(t) > 255:
                p.append("respacing took a macro over 255 characters (%d)" % len(t))
        # a name written with "()" (a bracket at its end) is looked up without it
        m5, ff = lua.eval("{}"), "/castsequence [form:3] reset=target Faerie Fire (Feral)(), Rake, Claw"
        ranks["Faerie Fire (Feral)"] = 16857
        a5, _ = R2(ff, idOf, m5)
        ranks["Faerie Fire (Feral)"] = 17390
        b5, _ = R2(ff, idOf, m5)
        if a5 == b5:
            p.append("a new rank of Faerie Fire (Feral) kept the cat's sequence text: %r" % b5)
        # clauses, ! and null, a trailing newline
        m4 = lua.eval("{}")
        two = "/castsequence [form:3] reset=target !Rake, Claw, Rip; [form:1] reset=5 Maul, null\n"
        ranks["Rake"], ranks["Maul"] = 1822, 6807
        a, _ = R2(two, idOf, m4)
        ranks["Rake"] = 1823
        b, _ = R2(two, idOf, m4)
        if a != two or b == two or not b.endswith("\n") or b.replace(", ", ",") != two.replace(", ", ","):
            p.append("clauses, ! and null or the trailing newline went wrong: %r -> %r" % (a, b))
        # in the client: learning Moonfire rank 3 puts F's sequence on new text
        lua = new_lua()
        set_class(lua, "DRUID", 11, 16, druid_spells(16))
        lua.execute("""STUB.book = { {"Moonfire", 1, 8921}, {"Moonfire", 2, 8924}, {"Rejuvenation", 1, 774}, {"Bear Form", 0, 5487} }
                       STUB.buffs = { ["Mark of the Wild"] = true, ["Thorns"] = true } STUB.form = 0
                       STUB.targetName = "Thistle Bear" STUB.targetLevel = 13 STUB.targetClass = "normal" """)
        ns, errs = load_addon(lua)
        p += errs
        fire, tick = lua.eval("STUB.fire"), lua.eval("STUB.tick")
        for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
            p += lua_list(fire(e, "OneKeyDruid"))
        p += lua_list(tick(6, 0.25))
        main = lambda: str(macro_attrs(lua).get("OneKeyDruidButton:macrotext", ""))
        before = main()
        if "/castsequence" not in before or "Moonfire, Bear Form" not in before:
            return p + ["F has no Moonfire sequence at level 16: %r" % before]
        lua.execute('table.insert(STUB.book, {"Moonfire", 3, 8925})')
        p += lua_list(fire("SPELLS_CHANGED"))
        p += lua_list(tick(6, 0.25))
        after = main()
        if after == before:
            p.append("F kept the sequence text the client had seen with Moonfire rank 2")
        if after.replace(", ", ",") != before.replace(", ", ",") or len(after) >= len(before):
            p.append("F changed more than the spacing: %r -> %r" % (before, after))
        p += lua_list(fire("SPELLS_CHANGED"))
        p += lua_list(tick(6, 0.25))
        if main() != after:
            p.append("a spellbook event with no new rank changed F again")
        # the pull: the fight's text goes on with the new spacing too
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        if ", Bear Form, Bear Form" in main() and "Moonfire, Bear Form" in main():
            p.append("the fight start put the old text back: %r" % main())
        # every other class: the warrior's Rend once a target
        lua, ns2, errs, fire, tick = class_session("WARRIOR", 1, 30, drop=("Mortal Strike", "Bloodthirst"),
                                                   setup='STUB.book = { {"Rend", 3, 6547} } STUB.buffs = { ["Battle Shout"] = true } '
                                                         'STUB.targetName = "Wolf" STUB.targetLevel = 29 STUB.targetClass = "normal"')
        p += errs
        wmain = lambda: str(macro_attrs(lua).get("OneKeyMain:macrotext", ""))
        w1 = wmain()
        if "Rend, null" not in w1:
            return p + ["the warrior's F has no Rend sequence: %r" % w1]
        lua.execute('table.insert(STUB.book, {"Rend", 4, 6548})')
        p += lua_list(fire("SPELLS_CHANGED"))
        p += lua_list(tick(6, 0.25))
        if wmain() == w1 or "Rend,null" not in wmain():
            p.append("the warrior's Rend sequence kept its text after Rend rank 4: %r" % wmain())
        for v in lua_list(lua.eval("STUB.violations")):
            p.append("taint: " + v)
        return p

    @S.test("questdata: every record parses and its references resolve")
    def _():
        lua = new_lua()
        ns, errs = load_addon(lua, ["QuestData.lua"])
        if errs:
            return errs
        Q = ns.QDB
        p, missing_start, n = [], 0, 0
        npcs, objs, items = Q.n, Q.o, Q.i
        for qid in Q.q.keys():
            n += 1
            f = str(Q.q[qid]).split("|")
            if len(f) != 17:
                p.append("quest %s: %d fields" % (qid, len(f)))
                continue
            if not re.match(r"^D?E?U?$", f[13]) or not re.match(r"^\d*$", f[14]) or not re.match(r"^\d$", f[15]):
                p.append("quest %s: bad flags, mob level or chain count: %r" % (qid, f[13:16]))
            starts = [s for s in f[3].split(",") if s]
            if not starts:
                continue
            s = starts[0]
            ok = objs[int(s[1:])] if s.startswith("o") else npcs[int(s)]
            if not ok:
                missing_start += 1
            for o in [x for x in f[8].split(",") if x]:
                m = re.match(r"^([kioa])(\d+)", o)
                if not m:
                    p.append("quest %s: bad objective %r" % (qid, o))
                elif m.group(1) == "i" and not items[int(m.group(2))]:
                    pass  # items without a known source exist in the data
        if n < 3000:
            p.append("only %d quests" % n)
        # what the solo rating stands on, checked against well-known quests
        f = lambda qid: str(Q.q[qid]).split("|")
        if "E" not in f(176)[13]:
            p.append("Wanted: Hogger (176) is not marked elite: %r" % f(176)[13:15])
        if f(12)[13] != "" or f(12)[14] != "13" or "15 Defias Trappers" not in f(12)[16]:
            p.append("The People's Militia (12): flags, mob level or task line wrong: %r" % f(12)[13:])
        if f(12)[9] != "1436":
            p.append("The People's Militia (12) is not placed in Westfall (1436): %r" % f(12)[9])
        # dungeon quests: pfQuest has no position for most dungeon mobs, so a
        # target, an item source or a hand-in with no place outdoors marks them
        for qid, name in ((166, "The Defias Brotherhood"), (1198, "In Search of Thaelrid"), (1013, "The Book of Ur"),
                          (1098, "Deathstalkers in Shadowfang"), (4241, "Marshal Windsor"), (2278, "The Platinum Discs")):
            if not f(qid)[0].startswith(name) or not f(qid)[13]:
                p.append("%s (%d) carries no flag: it would be rated solo" % (name, qid))
        # ordinary quests must not: a cooking quest is not "too high" for
        # the mob that drops its meat a little more often three zones away
        for qid, name, lo, hi in ((22, "Goretusk Liver Pie", 10, 14), (38, "Westfall Stew", 10, 15), (418, "Thelsamar Blood Sausages", 9, 14),
                                  (385, "Crocolisk Hunting", 10, 16), (488, "Zenn's Bidding", 3, 7), (102, "Patrolling Westfall", 12, 15)):
            r = f(qid)
            if not r[0].startswith(name) or r[13] or not (lo <= int(r[14] or 0) <= hi):
                p.append("%s (%d): flags %r, mob level %r (expected none, %d-%d)" % (name, qid, r[13], r[14], lo, hi))
        # a quest started by an object takes its faction from who it is handed in to
        if f(398)[12] != "2" or f(2933)[12] != "2":
            p.append("Wanted: Maggot Eye (398) and Venom Bottles (2933) are not Horde quests: %r %r" % (f(398)[12], f(2933)[12]))
        deadmines = [q for q in Q.q.keys() if str(Q.q[q]).startswith("Collecting Memories|")]
        if not deadmines or not f(deadmines[0])[13]:
            p.append("Collecting Memories (the Deadmines) is not marked as a group quest")
        # an item many mobs drop: the ones in the quest's own zone, near its level
        goulash = f(92)
        if goulash[9] != "1433" or not (15 <= int(goulash[14] or 0) <= 20):
            p.append("Redridge Goulash (92) is not a Redridge quest with level 15-20 mobs: %r" % goulash[9:15])
        hogger = str(npcs[448]).split("|")
        if hogger[0] != "Hogger" or hogger[3] != "11" or hogger[4] != "1":
            p.append("Hogger: level and rank not in the npc record: %r" % hogger)
        # positions checked in the game (WoW: Forever): Chef Breanna in Lakeshire
        # stood 36 yards from a player at 17.9, 46.3 on the Redridge map
        cb = str(npcs[343] or "")
        m = re.match(r"Chef Breanna\|1433\|([\d.]+),([\d.]+)", cb)
        if not m or abs(float(m.group(1)) - 17.9) > 2 or abs(float(m.group(2)) - 46.3) > 3:
            p.append("Chef Breanna not where the game shows her: " + cb)
        head = read(os.path.join(ADDON, "QuestData.lua"))[:1500]
        if "extract_pfquest.py" not in head or "revision" not in head:
            p.append("QuestData.lua does not name its generator and pfQuest revision")
        if missing_start > n * 0.02:
            p.append("%d of %d quests have a giver with no location" % (missing_start, n))
        return p

    @S.test("questhelp: hints for an Alliance druid in Darkshore, Redridge and Stranglethorn")
    def _():
        p = []
        for zone, mapid, level in (("Darkshore", 1439, 14), ("Redridge Mountains", 1433, 20),
                                   ("Stranglethorn Vale", 1434, 35)):
            lua = new_lua()
            set_class(lua, "DRUID", 11, level, druid_spells(level))
            lua.execute('STUB.zone = "%s" STUB.map = %d STUB.quests = {} STUB.flagged = {}' % (zone, mapid))
            ns, errs = load_addon(lua, ["QuestData.lua", "QuestHelp.lua"])
            p += errs
            best = ns.QH.Refresh(level)
            hint = ns.QH.Hint()
            if not hint:
                p.append("%s level %d: no hint" % (zone, level))
            # nothing for the Horde or for another class
            L = ns.QH
            out = []
            L.List(lambda s: out.append(s), 50)
            text = "\n".join(out)
            # every offered quest by title must have an Alliance or neutral record
            horde_only = set()
            qdb = ns.QDB.q
            for qid in qdb.keys():
                f = str(qdb[qid]).split("|")
                if f[-1] == "2":
                    horde_only.add(f[0].strip())
            alliance = {str(qdb[q]).split("|")[0].strip() for q in qdb.keys() if str(qdb[q]).split("|")[-1] != "2"}
            # known Horde quests, independent of the data's own faction field
            for t in ("The Defense of Grom'gol", "Mok'thardin's Enchantment", "Hunt for Yenniku"):
                if t in text or t in (hint or ""):
                    p.append("%s level %d: Horde quest offered: %s (known Horde)" % (zone, level, t))
            for t in sorted(horde_only - alliance):
                if t in text or t in (hint or ""):
                    p.append("%s level %d: Horde quest offered: %s" % (zone, level, t))
        return p

    @S.test("questdatanew: the Forever quests from All The Things parse, carry their notice and repeat nothing")
    def _():
        p = []
        lua = new_lua()
        ns, errs = load_addon(lua, ["QuestData.lua", "QuestDataNew.lua"])
        if errs:
            return errs
        X, Q = ns.QDBX, ns.QDB.q
        n = 0
        for qid in X.keys():
            n += 1
            f = str(X[qid]).split("|")
            if len(f) != 9:
                p.append("quest %s: %d fields" % (qid, len(f)))
                continue
            if Q[qid]:
                p.append("quest %s is in QuestData.lua too" % qid)
            if int(qid) < 20000:
                p.append("quest %s is a Classic id, not one Forever added" % qid)
            if int(f[0] or 0) < 1:
                p.append("quest %s has no level: it would be offered at every level" % qid)
            # one side only in the starting zones and capitals
            # Ratchet gives quests to both sides: no side from the zone in the Barrens
            if int(qid) in (92706, 97253) and f[1] != "":
                p.append("quest %s at Ratchet got a side from its zone: %r" % (qid, f[1]))
            if (f[3] in ("1420", "1412", "1411", "1454", "1456", "1458") and f[1] != "2") or \
               (f[3] in ("1429", "1426", "1438", "1453", "1455", "1457") and f[1] != "1"):
                p.append("quest %s on map %s has faction %r" % (qid, f[3], f[1]))
            xy = f[4].split(",")
            if not f[3].isdigit() or len(xy) != 2 or not all(0 <= float(v) <= 100 for v in xy):
                p.append("quest %s: no map or a point off the map: %r %r" % (qid, f[3], f[4]))
            if f[1] not in ("", "1", "2") or not re.match(r"^\d+$", f[0]) or not re.match(r"^B?$", f[6]):
                p.append("quest %s: bad level, faction or flags: %r" % (qid, f))
        if n < 500:
            p.append("only %d quests" % n)
        head = read(os.path.join(ADDON, "QuestDataNew.lua"))[:900]
        for need in ("All The Things", "MIT", "extract_att.py", "revision"):
            if need not in head:
                p.append("QuestDataNew.lua does not name %s in its header" % need)
        text = read(os.path.join(ADDON, "QuestDataNew.lua"))
        if "lore" in text or "description" in text:
            p.append("QuestDataNew.lua holds text fields; only ids, levels and positions belong there")
        return p

    def quest_session(level, mapid, x, y, setup="", cls=("DRUID", 11)):
        lua = new_lua()
        set_class(lua, cls[0], cls[1], level, druid_spells(level) if cls[0] == "DRUID" else {})
        lua.execute('STUB.map = %d STUB.x = %f STUB.y = %f STUB.quests = {} STUB.flagged = {} '
                    'STUB.faction = "Alliance" STUB.raceId = 4 STUB.race = "NightElf" %s' % (mapid, x / 100.0, y / 100.0, setup))
        ns, errs = load_addon(lua, ["QuestData.lua", "QuestDataNew.lua", "QuestHelp.lua", "QuestList.lua"])
        errs += lua_list(lua.eval("STUB.fire")("PLAYER_LOGIN"))
        return lua, ns, errs

    @S.test("solo: hand-ins in other zones are a round, zone by zone with the most first; here they follow one another")
    def _():
        p = []
        done = (12, 9, 65)
        setup = 'STUB.quests = { %s } STUB.questDone = {} ' % ", ".join(
            '{ questID = %d, title = "Q%d", level = 12 }' % (i, i) for i in done)
        setup += " ".join("STUB.questDone[%d] = true" % i for i in done)
        lua, ns, errs = quest_session(12, 1429, 42, 65, setup)
        p += errs
        ns.QH.Refresh(12)
        rows = list(ns.QH.Plan().values())
        at = [i for i, r in enumerate(rows) if r.sep and "Hand-in round elsewhere" in r.sep]
        if not at:
            return p + ["no round: %r" % [str(r.sep or r.head) for r in rows][:8]]
        sep = str(rows[at[0]].sep)
        counts = [int(x.rsplit(" ", 1)[1]) for x in sep.split(": ", 1)[1].split(" \u00b7 ")]
        got = []
        for r in rows[at[0] + 1:]:
            if r.sep:
                break
            got.append((r.e.kind, r.e.p.map if r.e.p else None, r.e.q.id))
        if sum(counts) != 3 or counts != sorted(counts, reverse=True) or len(got) != 3:
            p.append("the round %r holds %r" % (sep, got))
        if any(k != "hand" for k, _, _ in got):
            p.append("not only hand-ins in the round: %r" % got)
        maps = [m for _, m, _ in got]
        if len([m for i, m in enumerate(maps) if i == 0 or maps[i - 1] != m]) != len(set(maps)):
            p.append("a zone is visited twice: %r" % got)
        return p

    @S.test("solo: the rating - elite and dungeon need a group, mobs or a quest 3 levels over are too hard, the game's tag wins")
    def _():
        p = []
        lua, ns, errs = quest_session(12, 1436, 56, 47)
        p += errs
        rate = ns.QH.Rate
        t = lambda **kw: lua.table_from(kw)
        cases = [
            (t(level=12, mob=13, flags=""), 12, None, "solo"),
            (t(level=12, mob=15, flags=""), 12, None, "hard"),
            (t(level=15, mob=0, flags=""), 12, None, "hard"),
            (t(level=14, mob=14, flags=""), 12, None, "solo"),
            (t(level=12, mob=12, flags="E"), 12, None, "group"),
            (t(level=12, mob=0, flags="U"), 12, None, "unsure"),
            (t(level=18, mob=19, flags="D"), 25, None, "group"),
            (t(level=5, mob=5, flags=""), 12, None, "low"),
            (t(level=12, mob=12, flags=""), 12, t(group=True), "group"),
            (t(level=0, mob=0, flags="", new=True, min=10), 12, None, "new"),
            (t(level=0, mob=0, flags="", new=True, min=10), 12, t(level=13, group=False), "solo"),
        ]
        for q, lvl, g, want in cases:
            got = rate(q, lvl, g)
            if got != want:
                p.append("level %s mob %s flags %r at %d: %s, expected %s" % (q.level, q.mob, q.flags, lvl, got, want))
        return p

    @S.test("solo: the plan for Westfall - hand-ins first, one walk through the solo quests, group quests apart with the reason")
    def _():
        p = []
        # level 14 at Sentinel Hill; The People's Militia (12) is done and
        # ready to hand in, The Defias Brotherhood chain is in the log
        setup = ('STUB.quests = { { questID = 12, title = "The People\'s Militia", level = 12 }, '
                 '{ questID = 102, title = "Patrolling Westfall", level = 14 } } '
                 'STUB.questDone = { [12] = true } '
                 'STUB.objectives = { [102] = { { text = "Gnoll Paw: 3/8", finished = false } } }')
        lua, ns, errs = quest_session(14, 1436, 56, 47, setup)
        p += errs
        ns.QH.Refresh(14)
        plan = [r for r in ns.QH.Plan().values()]
        if not plan:
            return p + ["no plan for Westfall at level 14"]
        heads = [str(r.sep or r.head) for r in plan]
        if "Hand in: The People's Militia" not in heads[0]:
            p.append("the hand-in is not the first row: %r" % heads[0])
        sep = next((i for i, h in enumerate(heads) if h.startswith("Not on your own")), None)
        walk = plan[:sep] if sep is not None else plan
        if len(walk) < 4:
            p.append("only %d rows before the group quests: %r" % (len(walk), heads[:6]))
        for r in walk:
            if r.rate in ("group", "hard") and r.e.kind != "hand":
                p.append("a %s quest is in the walk: %s" % (r.rate, r.head))
        # the quest in the log shows the game's own count of what is left
        mine = [r for r in plan if not r.sep and r.e.q.id == 102]
        if not mine or "Gnoll Paw: 3/8" not in str(mine[0].sub):
            p.append("Patrolling Westfall does not show what is left: %r" % [str(r.sub) for r in mine])
        # the walk never doubles back: each stop is the best next from the last
        if sep is not None:
            apart = plan[sep + 1:]
            if not apart or any(not r.sep and " — " not in str(r.head) for r in apart[:3]):
                p.append("the rows left apart do not say why: %r" % [str(r.head) for r in apart[:3]])
        # nothing for the Horde
        for h in heads:
            if "Grom'gol" in h:
                p.append("a Horde quest in the plan: %s" % h)
        # the hint never names a quest that needs a group while a solo one is there
        best = ns.QH.Refresh(14)
        if best and best[2].kind != "hand" and best[2].rate in ("group", "hard"):
            p.append("the hint names a %s quest: %s" % (best[2].rate, ns.QH.Hint()))
        return p

    @S.test("druid: a bear skips Rejuvenation before the form against a mob two levels under")
    def _():
        p = []
        lua = new_lua()
        nsl, _e = load_addon(lua, ["Logic.lua"])
        o = druid_macros(lua, nsl, 11, "bear")
        full, easy = str(o.fight), str(o.fightEasy or "")
        if "Rejuvenation" not in full:
            return ["the bear's fight macro has no Rejuvenation before the form: %r" % full]
        if not easy or "Rejuvenation" in easy or "Moonfire" not in easy or "Bear Form" not in easy or "!Maul" not in easy or "Wrath" not in easy:
            p.append("the macro for low mobs is wrong (no Rejuvenation; Wrath, Moonfire, the form and Maul stay): %r" % easy)
        if len(easy) > 255:
            p.append("the macro for low mobs is %d characters" % len(easy))
        # building it leaves the settings alone (they are the saved table)
        if nsl.Logic.DEFAULTS.prehot is not True or nsl.Logic.DEFAULTS.easyBuild is not None:
            p.append("building the macro for low mobs changed the settings")
        for lvl, mode in ((8, "bear"), (30, "cat"), (45, "cat")):
            if druid_macros(lua, nsl, lvl, mode).fightEasy:
                p.append("level %d %s: a macro for low mobs without a bear to fight as" % (lvl, mode))
        # in the client: chosen before the pull by the target's level
        lua = new_lua()
        set_class(lua, "DRUID", 11, 11, druid_spells(11))
        lua.execute('STUB.buffs = { ["Mark of the Wild"] = true, ["Thorns"] = true } STUB.form = 0 '
                    'STUB.targetName = "Gnarlpine Shaman" STUB.targetLevel = 8 STUB.targetClass = "normal"')
        ns, errs = load_addon(lua)
        p += errs
        fire, tick = lua.eval("STUB.fire"), lua.eval("STUB.tick")
        for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
            p += lua_list(fire(e, "OneKeyDruid"))
        lua.eval("STUB.slash")("log on")
        main = lambda: macro_attrs(lua).get("OneKeyDruidButton:macrotext", "")
        notes = lambda: [l.split("|")[6] for l in lua_list(lua.eval("OneKeyDruidDB.lines")) if l.split("|")[1] == "C+"]

        def fight():
            p.extend(lua_list(tick(6, 0.25)))
            before = main()
            p.extend(lua_list(fire("PLAYER_REGEN_DISABLED")))
            lua.execute("STUB.combat = true")
            during = main()
            lua.execute("STUB.combat = false")
            p.extend(lua_list(fire("PLAYER_REGEN_ENABLED")))
            if before and before != during:
                p.append("the pull and the fight hold different macros: %r / %r" % (before, during))
            return during

        cases = [(8, "normal", False, False, "three levels under"), (9, "normal", False, False, "two levels under"),
                 (10, "normal", False, True, "one level under"), (11, "normal", False, True, "its own level"),
                 (8, "elite", False, True, "an elite"), (8, "normal", True, False, "a player (the bear's PvP chain, 0.49.0)")]
        for lvl, cls, player, hot, what in cases:
            lua.execute('STUB.targetLevel = %d STUB.targetClass = "%s" STUB.targetIsPlayer = %s' % (lvl, cls, "true" if player else "false"))
            t = fight()
            if "Bear Form" not in t:
                p.append("%s: the key holds no fight macro: %r" % (what, t))
            elif ("Rejuvenation" in t) != hot:
                p.append("%s: Rejuvenation before the form is %s: %r" % (what, "missing" if hot else "still there", t))
        if lua.eval("OneKeyDruidDB.easyBuild") is not None or lua.eval("OneKeyDruidDB.prehot") is not True:
            p.append("the saved settings were changed by the macro for low mobs")
        if notes()[:2] != ["e", "e"] or "e" in notes()[2:]:
            p.append("the log does not note the fights without Rejuvenation with an e: %r" % notes())
        # /okd prehot off: one macro, nothing to choose
        lua.eval("STUB.slash")("prehot off")
        lua.execute('STUB.targetLevel = 8 STUB.targetClass = "normal" STUB.targetIsPlayer = false')
        t = fight()
        if "Rejuvenation" in t or notes()[-1] == "e":
            p.append("prehot off: Rejuvenation on the key, or the fight noted as e: %r, %r" % (t, notes()[-1]))
        return p

    @S.test("solo: a placeholder record is not trusted - the game's title for a quest in the log, never offered")
    def _():
        p = []
        # Forever reuses ids the old game left unused: 490 is "<UNUSED>" in
        # the data and a real quest in the player's log (Teldrassil, 8.12.)
        setup = ('STUB.quests = { { questID = 490, title = "The Glowing Fruit", level = 8 } } '
                 'STUB.questDone = { [490] = true }')
        lua, ns, errs = quest_session(10, 1438, 45, 50, setup)
        p += errs
        ns.QH.Refresh(10)
        heads = [str(r.sep or r.head) for r in ns.QH.Plan().values()]
        if not any("Hand in: The Glowing Fruit" in h for h in heads):
            p.append("the hand-in does not use the game's title: %r" % heads[:3])
        bad = [h for h in heads if "<UNUSED>" in h or "<NYI>" in h.upper() or "<TXT>" in h]
        if bad:
            p.append("a placeholder record is in the plan: %r" % bad[:3])
        # not in the log: no level fits an offer of such a record
        for lvl in (1, 7, 22, 30):
            lua2, ns2, errs2 = quest_session(lvl, 1438, 45, 50)
            p += errs2
            ns2.QH.Refresh(lvl)
            for r in ns2.QH.Plan().values():
                h = str(r.sep or r.head)
                if "<" in h:
                    p.append("level %d: a placeholder title is offered: %s" % (lvl, h))
        return p

    @S.test("solo: a finished quest handed in on another map does not break the list; no quest of the other side is offered")
    def _():
        p = []
        # The People's Militia is done; the player stands in Elwynn
        setup = ('STUB.quests = { { questID = 12, title = "The People\'s Militia", level = 12 }, '
                 '{ questID = 999002, title = "Odd One", level = 12 } } STUB.questDone = { [12] = true, [999002] = true }')
        lua, ns, errs = quest_session(12, 1429, 42, 65, setup)
        p += errs
        ns.QH.Refresh(12)
        ok, plan = lua.eval("pcall")(ns.QH.Plan, False)
        if not ok:
            return p + ["QH.Plan raised: %s" % plan]
        heads = [str(r.sep or r.head) for r in plan.values()]
        if not any("Hand-in round elsewhere" in h for h in heads) or not any("The People's Militia" in h for h in heads):
            p.append("the hand-in on another map is not in the hand-in round: %r" % heads[-4:])
        ns.QL.Toggle()
        ok, err = ns.QL.Refresh(True)
        if not ok or len(list(ns.QL.Rows().values())) < 2:
            p.append("the list window does not draw: %r" % err)
        # an Alliance night elf in Tirisfal, a Horde orc in Teldrassil
        for fac, race, mapid, lvl, x, y in (("Alliance", 4, 1420, 10, 60, 52), ("Horde", 2, 1438, 6, 56, 60)):
            lua, ns, errs = quest_session(lvl, mapid, x, y)
            lua.execute('STUB.faction = "%s" STUB.raceId = %d' % (fac, race))
            ns, errs2 = load_addon(lua, ["QuestData.lua", "QuestDataNew.lua", "QuestHelp.lua"])
            p += errs + errs2
            ns.QH.Refresh(lvl)
            rows = [r for r in ns.QH.Plan().values() if not r.sep and r.e.kind == "take" and r.e.d < 999]
            if rows:
                p.append("%s on map %d is offered %d quests of the other side, e.g. %s" % (fac, mapid, len(rows), rows[0].head))
        return p

    @S.test("solo: a quest the game tags for a group is left apart, and Hogger is named elite before you take it")
    def _():
        p = []
        setup = ('STUB.quests = { { questID = 102, title = "Patrolling Westfall", level = 14, suggestedGroup = 3 } } '
                 'STUB.questTag = { [102] = 1 }')
        lua, ns, errs = quest_session(14, 1436, 56, 47, setup)
        p += errs
        ns.QH.Refresh(14)
        plan = [r for r in ns.QH.Plan().values()]
        heads = [str(r.sep or r.head) for r in plan]
        sep = next((i for i, h in enumerate(heads) if h.startswith("Not on your own")), None)
        at = next((i for i, r in enumerate(plan) if not r.sep and r.e.q.id == 102), None)
        if sep is None or at is None or at < sep or "needs a group" not in heads[at]:
            p.append("the group quest is not left apart with its reason: %r" % heads)
        # Elwynn at level 10, by the Hogger poster
        lua, ns, errs = quest_session(10, 1429, 24, 78)
        p += errs
        ns.QH.Refresh(10)
        rows = [r for r in ns.QH.Plan().values() if not r.sep and "Hogger" in str(r.head)]
        if not rows or rows[0].rate != "group" or "elite" not in str(rows[0].head):
            p.append("Wanted: Hogger is not offered as an elite quest: %r" % [str(r.head) for r in rows])
        return p

    @S.test("solo: quests Forever added are offered where they start, with the server's title or a plain name")
    def _():
        p = []
        lua, ns, errs = quest_session(6, 2521, 48, 78, 'STUB.questTitles = {}')
        p += errs
        ns.QH.Refresh(6)
        plan = [r for r in ns.QH.Plan().values() if not r.sep]
        new = [r for r in plan if r.rate == "new"]
        if not new:
            return p + ["no Forever quest offered on Zephras Isle (map 2521) at level 6: %r" % [str(r.head) for r in plan[:5]]]
        if "New Forever quest #" not in str(new[0].head) or "new in Forever" not in str(new[0].head):
            p.append("a new quest without a title is not named plainly: %r" % str(new[0].head))
        qid = new[0].e.q.id
        lua.execute('STUB.questTitles[%d] = "A Wind From The Isle"' % qid)
        ns.QH.Refresh(6)
        plan = [r for r in ns.QH.Plan().values() if not r.sep and r.e.q.id == qid]
        if not plan or "A Wind From The Isle" not in str(plan[0].head):
            p.append("the server's title is not used once known: %r" % [str(r.head) for r in plan])
        # a quest of the log no data file knows: the game's own point is the place
        setup = ('STUB.quests = { { questID = 999001, title = "Strange Tides", level = 6 } } '
                 'STUB.objectives = { [999001] = { { text = "Tide Crawler slain: 0/6", finished = false } } } '
                 'STUB.questPoi = { [2521] = { { questID = 999001, x = 0.52, y = 0.71 } } }')
        lua, ns, errs = quest_session(6, 2521, 48, 78, setup)
        p += errs
        ns.QH.Refresh(6)
        rows = [r for r in ns.QH.Plan().values() if not r.sep and r.e.q.id == 999001]
        if not rows or "Tide Crawler slain: 0/6" not in str(rows[0].head) or "52,71" not in str(rows[0].head) or not rows[0].go:
            p.append("an unknown quest does not use the game's point and count: %r" % [str(r.head) for r in rows])
        return p

    @S.test("solo: the list window - a left click sets the map pin and says what to do, a right click leaves the quest out; in a fight too")
    def _():
        p = []
        lua, ns, errs = quest_session(14, 1436, 56, 47)
        p += errs
        QL = ns.QL
        lua.eval("STUB.slash") if False else None
        QL.Toggle()
        rows = [r for r in QL.Rows().values()]
        if not QL.IsShown() or len(rows) < 3:
            return p + ["the list does not open with rows: %d" % len(rows)]
        first = next(i for i, r in enumerate(rows, 1) if not r.sep)
        lua.execute("STUB.waypoint = nil STUB.printed = {}")
        if QL.Press(first, "LeftButton") != "go" or not lua.eval("STUB.waypoint"):
            p.append("a left click does not set the game's waypoint")
        wp = lua.eval("STUB.waypoint")
        if wp and (wp[1] != 1436 or not (0 <= wp[2] <= 1 and 0 <= wp[3] <= 1)):
            p.append("the waypoint is not a point on the Westfall map: %r" % [wp[1], wp[2], wp[3]])
        said = "\n".join(str(x) for x in lua.eval("STUB.printed").values())
        if "map pin and arrow" not in said or str(rows[first - 1].head) not in said:
            p.append("the chat does not say what to do: %r" % said[:200])
        head = str(rows[first - 1].head)
        if QL.Press(first, "RightButton") != "skip":
            p.append("a right click does not leave the quest out")
        if any(str(r.head) == head for r in QL.Rows().values() if not r.sep):
            p.append("the quest left out is still in the list: %s" % head)
        # in a fight: clicking and closing are plain frames, nothing secure
        lua.execute("STUB.combat = true STUB.violations = {}")
        QL.Press(first, "LeftButton")
        QL.Toggle()
        QL.Toggle()
        v = [str(x) for x in lua.eval("STUB.violations").values()]
        if v:
            p.append("the list touched secure state in a fight: %r" % v[:2])
        # a row that is only a heading does nothing
        lua.execute("STUB.combat = false")
        rows = [r for r in QL.Rows().values()]
        seps = [i for i, r in enumerate(rows, 1) if r.sep]
        if seps and QL.Press(seps[0], "LeftButton") is not None:
            p.append("a heading row answers a click")
        return p

    @S.test("performance: QuestHelp.Refresh stays inside its frame budget")
    def _():
        if COVERAGE:
            return []  # the line hook distorts timing
        lua = new_lua()
        set_class(lua, "DRUID", 11, 20, druid_spells(20))
        lua.execute('STUB.zone = "Redridge Mountains" STUB.map = 1433 STUB.quests = {} STUB.flagged = {}')
        ns, errs = load_addon(lua, ["QuestData.lua", "QuestHelp.lua"])
        if errs:
            return errs
        bench = lua.eval("""function(QH, n)
            local t = os.clock()
            for i = 1, n do QH.Refresh(20) QH.Hint() end
            return (os.clock() - t) / n * 1000
        end""")
        bench(ns.QH, 5)  # warm up
        ms = bench(ns.QH, 50)
        print("     QuestHelp.Refresh+Hint: %.2f ms per call" % ms)
        # Refresh runs on quest-log and zone events and every few seconds, never
        # per frame; 8 ms here leaves room for a slower game machine.
        return [] if ms < 8 else ["Refresh+Hint took %.2f ms (budget 8 ms)" % ms]

    @S.test("security: static scan finds nothing")
    def _():
        sys.path.insert(0, os.path.join(ROOT, "security"))
        import scan
        return ["%s:%d %s: %s" % f for f in scan.scan(ADDON)]

    @S.test("druid: Ctrl+F behind the target is the bleed loop - Rake, three Shreds, Rip, starting over after 8 s - out of stealth, the opener in Prowl")
    def _():
        p = []
        lua = new_lua()
        nsl, _ = load_addon(lua, ["Logic.lua"])
        for lvl in (20, 24, 31, 32, 40, 60):
            for mode in ("cat", "bear"):
                o = druid_macros(lua, nsl, lvl, mode)
                b = o.behind or ""
                if len(b) > 255:
                    p.append("level %d %s: Ctrl+F is %d characters" % (lvl, mode, len(b)))
                lines = b.split("\n")
                seqs = [l for l in lines if l.startswith("/castsequence")]
                if lvl < 24:
                    if seqs or "/cast [form:3] Shred" not in b:
                        p.append("level %d: before Rake Ctrl+F is not plain Shred: %r" % (lvl, b))
                    continue
                want = "/castsequence [form:3,nostealth] reset=8/target Rake, Shred, Shred, Shred, Rip"
                if seqs != [want]:
                    p.append("level %d %s: Ctrl+F has no bleed loop: %r" % (lvl, mode, b))
                    continue
                fallback = "/cast [form:3,nostealth] Shred"
                if fallback not in lines or lines.index(fallback) != lines.index(want) + 1:
                    p.append("level %d %s: no Shred right after the loop (a Rip with no combo points): %r" % (lvl, mode, b))
                opener = "Ravage" if lvl >= 32 else "Shred"
                stealth = [i for i, l in enumerate(lines) if l == "/cast [form:3,stealth] %s" % opener]
                if not stealth or stealth[0] < lines.index(want):
                    p.append("level %d %s: the Prowl opener %s is missing or comes before the loop: %r" % (lvl, mode, opener, b))
                if "/startattack [harm,nostealth]" not in lines or "/startattack [harm]" in lines:
                    p.append("level %d %s: the swing could start in Prowl: %r" % (lvl, mode, b))
                if "Faerie Fire" in b:
                    p.append("level %d %s: Faerie Fire on both keys would wait out its cooldown: %r" % (lvl, mode, b))
                if not o.behindIsShred:
                    p.append("level %d: the HUD does not know Ctrl+F is the behind key" % lvl)
        return p

    @S.test("druid: an elite, a rare or a boss gets the cat's bleed loop on F - Faerie Fire, Rake, three Claws, Rip - chosen before the pull")
    def _():
        p = []
        lua = new_lua()
        nsl, _ = load_addon(lua, ["Logic.lua"])
        for lvl in (24, 32, 40, 60):
            o = druid_macros(lua, nsl, lvl, "cat")
            want = "/castsequence [form:3] reset=target Faerie Fire (Feral)(), Rake, Claw, Claw, Claw, Rip\n/cast [form:3] Claw"
            boss = o.fightBoss or ""
            a = [l for l in o.fight.split("\n") if l.startswith("/castsequence [form:3]")]
            if want not in boss or len(boss) > 255 or not a or boss.replace(want, "") != o.fight.replace(a[0], ""):
                p.append("level %d: the elite plan is not the fight macro with the bleed loop: %r" % (lvl, boss))
        if druid_macros(lua, nsl, 22, "cat").fightBoss or druid_macros(lua, nsl, 40, "bear").fightBoss:
            p.append("an elite plan before Rake, or for the bear")
        # Core: picked by the target before the fight
        lua = new_lua()
        set_class(lua, "DRUID", 11, 40, druid_spells(40))
        lua.execute('STUB.buffs = { ["Mark of the Wild"] = true, ["Thorns"] = true } STUB.form = 3 STUB.targetName = "Wolf" STUB.targetLevel = 39 STUB.targetClass = "normal"')
        ns, errs = load_addon(lua)
        p += errs
        fire, tick = lua.eval("STUB.fire"), lua.eval("STUB.tick")
        for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
            p += lua_list(fire(e, "OneKeyDruid"))
        main = lambda: macro_attrs(lua).get("OneKeyDruidButton:macrotext", "")
        loop = "Rake, Claw, Claw, Claw, Rip\n"
        for cls, lvl, want in (("normal", 39, False), ("elite", 41, True), ("rareelite", 40, True),
                               ("worldboss", -1, True), ("normal", -1, True), ("rare", 40, False)):
            lua.execute('STUB.targetClass = "%s" STUB.targetLevel = %d' % (cls, lvl))
            p += lua_list(fire("PLAYER_TARGET_CHANGED"))
            p += lua_list(tick(2, 0.25))
            # the fight starts (the event comes before the lockdown)
            p += lua_list(fire("PLAYER_REGEN_DISABLED"))
            lua.execute("STUB.combat = true")
            got = (loop in main() + "\n")
            lua.execute("STUB.combat = false")
            p += lua_list(fire("PLAYER_REGEN_ENABLED"))
            if got != want:
                p.append("%s level %d: the bleed loop on F is %s: %r" % (cls, lvl, got, main()))
        return p

    @S.test("sim: the level 60 feral simulator ranks the bleed loop over Shred alone and close to the best priority")
    def _():
        import importlib.util
        spec = importlib.util.spec_from_file_location("feral", os.path.join(ROOT, "tools", "sim", "feral.py"))
        F = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(F)
        p, P = [], dict(F.PARAMS)
        dps = lambda fac, sc: F.summary(F.run(fac, sc, P, 60, 2))[0]
        opt = dps(lambda: F.Optimal(), "boss_behind")
        loop = dps(lambda: F.Sequence(["Rake", "Shred", "Shred", "Shred", "Rip"]), "boss_behind")
        shred = dps(lambda: F.Spam("Shred"), "boss_behind")
        if not (shred < loop <= opt * 1.01 and loop > 0.90 * opt):
            p.append("behind a boss: Shred only %.0f, loop %.0f, best %.0f" % (shred, loop, opt))
        front = dps(lambda: F.Sequence(["Faerie Fire", "Rake", "Claw", "Claw", "Claw", "Rip"]), "boss_front")
        now = dps(lambda: F.Sequence(F.CURRENT["F now"]), "boss_front")
        if not front > now:
            p.append("in front of a boss the loop %.0f is not over the long sequence %.0f" % (front, now))
        # a step that cannot go off stops the sequence: Shred from the front never moves on
        f = F.Fight(P, F.random.Random(1), False, length=10)
        sq = F.Sequence(["Shred", "Claw"])
        for _ in range(30):
            f.advance(f.t + 0.2)
            sq.press(f)
        if sq.i != 0 or f.casts:
            p.append("a Shred from the front moved the sequence on: %r" % f.casts)
        return p

    @S.test("druid: the bear against a player - no caster opener, Faerie Fire once, Maul, no Bash on F; the HUD says when Bash on Alt+F is worth it")
    def _():
        p = []
        lua = new_lua()
        nsl, _e = load_addon(lua, ["Logic.lua"])
        for lvl in (12, 21):
            t = str(druid_macros(lua, nsl, lvl, "bear").pvp or "")
            if not t or len(t) > 255:
                p.append("level %d: no bear PvP macro within 255: %r" % (lvl, t))
                continue
            if "Rejuvenation" in t or "Wrath" in t or "Moonfire" in t:
                p.append("level %d: the chain opens in caster form: %r" % (lvl, t))
            if "/cast [noform,harm,nodead] Bear Form" not in t or "!Maul" not in t:
                p.append("level %d: the chain lacks the bear or Maul: %r" % (lvl, t))
            if lvl >= 18 and "reset=target/combat Faerie Fire (Feral)(), null" not in t:
                p.append("level %d: the chain lacks Faerie Fire once a fight: %r" % (lvl, t))
            if "Bash" in t:
                p.append("level %d: Bash is on F (the owner presses it, 12.12.): %r" % (lvl, t))
        # in the client: the chain on F against every class; the HUD names
        # Alt+F Bash against a melee player, waits for a caster's cast
        lua = new_lua()
        set_class(lua, "DRUID", 11, 21, druid_spells(21))
        lua.execute('STUB.buffs = { ["Mark of the Wild"] = true, ["Thorns"] = true } STUB.form = 0 '
                    'STUB.targetName = "Grimbold" STUB.targetLevel = 21 STUB.targetClass = "normal" STUB.targetIsPlayer = true')
        ns, errs = load_addon(lua)
        p += errs
        fire, tick = lua.eval("STUB.fire"), lua.eval("STUB.tick")
        for e in ("ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"):
            p += lua_list(fire(e, "OneKeyDruid"))
        lua.eval("STUB.slash")("mode bear")
        lua.eval("STUB.slash")("log on")
        main = lambda: macro_attrs(lua).get("OneKeyDruidButton:macrotext", "")
        notes = lambda: [l.split("|")[6] for l in lua_list(lua.eval("OneKeyDruidDB.lines")) if l.split("|")[1] == "C+"]
        lua.execute("STUB.form = 1")
        for cls, stun in (("WARRIOR", True), ("ROGUE", True), ("PALADIN", True), ("HUNTER", True),
                          ("MAGE", False), ("PRIEST", False), ("WARLOCK", False), ("DRUID", True), ("SHAMAN", True)):
            lua.execute('STUB.targetClassFile = "%s"' % cls)
            p.extend(lua_list(fire("PLAYER_TARGET_CHANGED")))
            p.extend(lua_list(tick(6, 0.25)))
            p.extend(lua_list(fire("PLAYER_REGEN_DISABLED")))
            lua.execute("STUB.combat = true")
            t = main()
            p.extend(lua_list(tick(2, 0.25)))
            hud = str(ns.DruidHud() or "")
            if not stun:
                p.extend(lua_list(tick(32, 0.25)))  # 8 s in: no more waiting for his cast
                if "STUN! Shift+F: Bash" not in str(ns.DruidHud() or ""):
                    p.append("%s: 8 s into the fight no STUN!: %r" % (cls, ns.DruidHud()))
            lua.execute("STUB.combat = false")
            p.extend(lua_list(fire("PLAYER_REGEN_ENABLED")))
            if "Rejuvenation" in t or "!Maul" not in t or "Bash" in t:
                p.append("%s: the key holds no bear PvP chain without Bash: %r" % (cls, t))
            if ("STUN!" in hud) != stun:
                p.append("%s: the STUN! hint is %s: %r" % (cls, "missing" if stun else "there", hud))
        if notes()[-9:] != ["p"] * 9:
            p.append("the log does not note the bear's PvP chain p: %r" % notes())
        # after his own Bash no STUN! for its minute; in cat form two presses
        lua.execute('STUB.targetClassFile = "WARRIOR"')
        p.extend(lua_list(fire("PLAYER_TARGET_CHANGED")))
        p.extend(lua_list(fire("PLAYER_REGEN_DISABLED")))
        lua.execute("STUB.combat = true")
        p.extend(lua_list(tick(2, 0.25)))
        p.extend(lua_list(lua.eval("STUB.castDone")(5211)))
        p.extend(lua_list(tick(2, 0.25)))
        if "STUN!" in str(ns.DruidHud() or ""):
            p.append("STUN! right after a Bash: %r" % ns.DruidHud())
        p.extend(lua_list(tick(200, 0.25)))  # 50 s
        if "STUN!" in str(ns.DruidHud() or ""):
            p.append("STUN! 50 s after a Bash: %r" % ns.DruidHud())
        p.extend(lua_list(tick(48, 0.25)))  # 62 s
        if "STUN!" not in str(ns.DruidHud() or ""):
            p.append("no STUN! 62 s after a Bash: %r" % ns.DruidHud())
        lua.execute("STUB.form = 3")
        p.extend(lua_list(tick(2, 0.25)))
        if "STUN! Shift+F twice: bear, then Bash" not in str(ns.DruidHud() or ""):
            p.append("a cat is not told two presses: %r" % ns.DruidHud())
        lua.execute("STUB.form = 1 STUB.combat = false")
        p.extend(lua_list(fire("PLAYER_REGEN_ENABLED")))
        # a mob of a melee class is no player: no STUN!
        lua.execute('STUB.targetIsPlayer = false STUB.targetClassFile = "WARRIOR" STUB.targetName = "Defias Thug"')
        p.extend(lua_list(fire("PLAYER_TARGET_CHANGED")))
        p.extend(lua_list(fire("PLAYER_REGEN_DISABLED")))
        lua.execute("STUB.combat = true")
        p.extend(lua_list(tick(2, 0.25)))
        if "STUN!" in str(ns.DruidHud() or ""):
            p.append("a mob gets the STUN! hint: %r" % ns.DruidHud())
        return p

    @S.test("interrupt: warrior, priest, warlock, hunter and shaman have one on Ctrl+G in a fight, named by the HUD; Shadowmeld stays out of combat")
    def _():
        p = []
        cases = (("WARRIOR", 1, 40, "Pummel", "Shield Bash"), ("PRIEST", 5, 40, "Silence", None),
                 ("WARLOCK", 9, 44, "Death Coil", None), ("HUNTER", 3, 40, "Scatter Shot", None),
                 ("SHAMAN", 7, 30, "Earth Shock", None))
        for cls, cid, lvl, spell, other in cases:
            lua, ns, errs, fire, tick = class_session(cls, cid, lvl, setup='STUB.targetName = "Defias Wizard" STUB.targetLevel = %d' % lvl)
            p += errs
            h = ns.OneKeyMacros.hide or ""
            if spell not in h or "[combat," not in h:
                p.append("%s: Ctrl+G lacks %s in a fight: %r" % (cls, spell, h))
            if other and other not in h:
                p.append("%s: Ctrl+G lacks %s: %r" % (cls, other, h))
            if len(h) > 255:
                p.append("%s: Ctrl+G is %d characters" % (cls, len(h)))
            p += lua_list(fire("PLAYER_TARGET_CHANGED"))
            # out of combat Ctrl+G holds no interrupt ([combat]): not named
            p += lua_list(fire("UNIT_SPELLCAST_START", "target", "x", 133))
            p += lua_list(tick(1, 0.25))
            if "Ctrl+G" in (ns.OneKeyAlert() or ""):
                p.append("%s: out of combat the HUD names Ctrl+G: %r" % (cls, ns.OneKeyAlert()))
            p += lua_list(fire("UNIT_SPELLCAST_STOP", "target", "x", 133))
            p += in_combat(lua, fire, tick)
            p += lua_list(fire("UNIT_SPELLCAST_START", "target", "x", 133))
            p += lua_list(tick(1, 0.25))
            a = ns.OneKeyAlert() or ""
            if spell not in a or "Ctrl+G" not in a:
                p.append("%s: the target casts, the HUD says %r" % (cls, a))
            p += lua_list(fire("UNIT_SPELLCAST_STOP", "target", "x", 133))
        # the warrior: Pummel in Berserker Stance, Shield Bash with a shield
        # on otherwise, in one press; the HUD only when the client says usable
        lua, ns, errs, fire, tick = class_session("WARRIOR", 1, 40, setup='STUB.targetName = "Defias Wizard" STUB.usable = { Pummel = false, ["Shield Bash"] = false }')
        p += errs
        h = ns.OneKeyMacros.hide or ""
        if "/cast [combat,stance:3,harm,nodead] Pummel" not in h or "[combat,nostance:3,equipped:Shields,harm,nodead] Shield Bash" not in h:
            p.append("the warrior's Ctrl+G is wrong: %r" % h)
        p += lua_list(fire("PLAYER_TARGET_CHANGED"))
        p += in_combat(lua, fire, tick)
        p += lua_list(fire("UNIT_SPELLCAST_START", "target", "x", 133))
        p += lua_list(tick(1, 0.25))
        if "CASTING" in (ns.OneKeyAlert() or ""):
            p.append("the warrior's interrupt is named when it cannot be used: %r" % ns.OneKeyAlert())
        lua.execute('STUB.usable["Shield Bash"] = true')
        p += lua_list(tick(1, 0.25))
        if "Shield Bash" not in (ns.OneKeyAlert() or ""):
            p.append("Shield Bash usable, the HUD says %r" % ns.OneKeyAlert())
        # a night elf keeps Shadowmeld on Ctrl+G out of combat, after the interrupt
        lua, ns, errs, fire, tick = class_session("WARRIOR", 1, 40, setup='STUB.known[20580] = "Shadowmeld" STUB.names[20580] = "Shadowmeld"')
        p += errs
        h = ns.OneKeyMacros.hide or ""
        if "/cast [nocombat] Shadowmeld" not in h or h.index("Shadowmeld") < h.index("Pummel"):
            p.append("a night elf's Shadowmeld is not after the interrupt on Ctrl+G: %r" % h)
        return p

    @S.test("shaman: against a player Frost Shock takes Earth Shock's place in the round; a shock starts the others' shared cooldown for the hint")
    def _():
        p = []
        lua, ns, errs, fire, tick = class_session("SHAMAN", 7, 30, setup='STUB.targetName = "Grimbold" STUB.targetLevel = 30 STUB.targetIsPlayer = true STUB.secretCooldown = true')
        p += errs
        v = ns.OneKeyMacros.pvp or ""
        if "Flame Shock, Stormstrike, Frost Shock" not in v or "reset=target/combat" not in v or "Earth Shock" in v:
            p.append("the shaman's PvP chain is wrong: %r" % v)
        p += lua_list(fire("PLAYER_TARGET_CHANGED"))
        p += in_combat(lua, fire, tick)
        p += lua_list(lua.eval("STUB.castDone")(8050))  # Flame Shock
        p += lua_list(fire("UNIT_SPELLCAST_START", "target", "x", 133))
        p += lua_list(tick(1, 0.25))
        if "Earth Shock" in (ns.OneKeyAlert() or ""):
            p.append("Earth Shock named while the shared cooldown runs: %r" % ns.OneKeyAlert())
        p += lua_list(fire("UNIT_SPELLCAST_STOP", "target", "x", 133))
        p += lua_list(tick(18, 0.25))
        p += lua_list(fire("UNIT_SPELLCAST_START", "target", "x", 133))
        p += lua_list(tick(1, 0.25))  # 5 s after the Flame Shock, a cast on
        if "Earth Shock" in (ns.OneKeyAlert() or ""):
            p.append("Earth Shock named 5 s into the shared 6 s cooldown: %r" % ns.OneKeyAlert())
        p += lua_list(fire("UNIT_SPELLCAST_STOP", "target", "x", 133))
        p += lua_list(tick(8, 0.25))  # 7 s
        p += lua_list(fire("UNIT_SPELLCAST_START", "target", "x", 133))
        p += lua_list(tick(1, 0.25))
        if "Earth Shock" not in (ns.OneKeyAlert() or ""):
            p.append("the shared cooldown over, no Earth Shock hint: %r" % ns.OneKeyAlert())
        return p

    @S.test("mage: a proc the client lights up - Ice Lance (Fingers of Frost) names Shift+F, Pyroblast the bar - and each glow goes in the log once")
    def _():
        lua, ns, p, fire, tick = mage_session(40, ("icelance", "pyroblast"))
        lua.eval("STUB.slash")("log on")
        lua.execute('STUB.targetName = "Boar" STUB.targetLevel = 40')
        p += lua_list(fire("PLAYER_TARGET_CHANGED"))
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        lua.execute("STUB.combat = true")
        p += lua_list(tick(2, 0.25))
        if "GLOWS" in (ns.OneKeyAlert() or ""):
            p.append("a glow hint with nothing lit: %r" % ns.OneKeyAlert())
        p += lua_list(fire("SPELL_ACTIVATION_OVERLAY_GLOW_SHOW", 30455))
        p += lua_list(tick(1, 0.25))
        a = ns.OneKeyAlert() or ""
        if "ICE LANCE GLOWS" not in a or "Shift+F" not in a:
            p.append("Ice Lance lit, the HUD says %r" % a)
        p += lua_list(fire("SPELL_ACTIVATION_OVERLAY_GLOW_SHOW", 30455))
        p += lua_list(fire("SPELL_ACTIVATION_OVERLAY_GLOW_HIDE", 30455))
        p += lua_list(tick(1, 0.25))
        if "GLOWS" in (ns.OneKeyAlert() or ""):
            p.append("the glow went out, the hint stays: %r" % ns.OneKeyAlert())
        p += lua_list(fire("SPELL_ACTIVATION_OVERLAY_GLOW_SHOW", 11366))
        p += lua_list(tick(1, 0.25))
        if "PYROBLAST GLOWS" not in (ns.OneKeyAlert() or ""):
            p.append("Pyroblast lit, the HUD says %r" % ns.OneKeyAlert())
        p += lua_list(fire("SPELL_ACTIVATION_OVERLAY_GLOW_SHOW", "secret"))
        lines = [l for l in lua_list(lua.eval("OneKeyDruidDB.lines")) if l.split("|")[1] == "O"]
        if [l.split("|")[2] for l in lines] != ["Ice Lance", "Pyroblast"]:
            p.append("the glows in the log: %r" % lines)
        return p

    @S.test("mage: Ice Lance glows right after Shift+F's Frostbolt - the hint says one press, not x2; after 6 s x2 again")
    def _():
        lua, ns, p, fire, tick = mage_session(40, ("icelance",))
        lua.execute('STUB.targetName = "Boar" STUB.targetLevel = 40')
        p += lua_list(fire("PLAYER_TARGET_CHANGED"))
        p += lua_list(fire("PLAYER_REGEN_DISABLED"))
        lua.execute("STUB.combat = true")
        p += lua_list(tick(2, 0.25))
        p += lua_list(lua.eval("STUB.click")("OneKeyHeal", True))
        p += lua_list(tick(1, 0.5))
        p += lua_list(lua.eval("STUB.castDone")(116))
        p += lua_list(fire("SPELL_ACTIVATION_OVERLAY_GLOW_SHOW", 30455))
        p += lua_list(tick(1, 0.25))
        a = ns.OneKeyAlert() or ""
        if "ICE LANCE GLOWS" not in a or "x2" in a:
            p.append("Shift+F's next step is Ice Lance, the HUD says %r" % a)
        p += lua_list(tick(12, 0.5))
        p += lua_list(fire("SPELL_ACTIVATION_OVERLAY_GLOW_SHOW", 30455))
        p += lua_list(tick(1, 0.25))
        a = ns.OneKeyAlert() or ""
        if "x2" not in a:
            p.append("6 s after the press the sequence starts over, the HUD says %r" % a)
        # Shift+F's Ice Lance starts the sequence over; F's Frostbolt after it
        # does not make Ice Lance the next step (review of 0.49.3)
        p += lua_list(lua.eval("STUB.click")("OneKeyHeal", True))
        p += lua_list(lua.eval("STUB.castDone")(30455))
        p += lua_list(tick(3, 0.5))
        p += lua_list(lua.eval("STUB.castDone")(116))
        p += lua_list(fire("SPELL_ACTIVATION_OVERLAY_GLOW_SHOW", 30455))
        p += lua_list(tick(1, 0.25))
        a = ns.OneKeyAlert() or ""
        if "ICE LANCE GLOWS" in a and "x2" not in a:
            p.append("after Shift+F's Ice Lance and F's Frostbolt, the HUD says %r" % a)
        return p

    @S.test("traceability: every requirement has a test")
    def _():
        p, names = [], [r["name"] for r in S.results]
        text = read(os.path.join(ROOT, "docs", "TEST_STRATEGY.md"))
        reqs = re.findall(r"^\| (REQ-\d+) \| [^|]+ \| ([^|]+) \|", text, re.M)
        if len(reqs) < 10:
            return ["only %d requirements found in TEST_STRATEGY.md" % len(reqs)]
        for req, tests in reqs:
            for t in (x.strip() for x in tests.split(";")):
                if t == "fuzz":
                    if not os.path.exists(os.path.join(ROOT, "tests", "fuzz_test.py")):
                        p.append("%s: fuzz test missing" % req)
                elif not any(n.startswith(t) for n in names):
                    p.append("%s: no test named %r" % (req, t))
        return p

    t0 = time.time()
    # the decorators already ran every test
    ok = sum(r["ok"] for r in S.results)
    for r in S.results:
        print(("PASS " if r["ok"] else "FAIL ") + r["name"] + " (%.2fs)" % r["secs"])
        for x in r["problems"]:
            print("     - " + x.replace("\n", "\n       "))
        if r["more"]:
            print("     ... and %d more" % r["more"])
    print("\n%d/%d passed" % (ok, len(S.results)))
    if a.json:
        with open(a.json, "w") as f:
            json.dump(S.results, f, indent=1)
    cov_ok = coverage_report(a.min_coverage) if COVERAGE else True
    sys.exit(0 if ok == len(S.results) and cov_ok else 1)


if __name__ == "__main__":
    main()
