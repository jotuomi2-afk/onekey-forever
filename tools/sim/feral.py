#!/usr/bin/env python3
"""Level 60 feral cat simulator for OneKey Forever.

Compares what one key does when it is held down (a /castsequence that moves
on when a step goes off and stops the macro when a step fails) with a
priority list that knows everything (energy, combo points, bleed timers).

    python3 tools/sim/feral.py                 # report for every scenario
    python3 tools/sim/feral.py --search        # best castsequence per scenario
    python3 tools/sim/feral.py --runs 400 --seed 3

Numbers are WoW: Forever level 60 estimates. Where a guide gave a Forever
number it is marked [F], a Classic 1.12 number [C], a guess [U]. Change
them in PARAMS (or with --set name=value) when the game's tooltips are read.
The ranking of the macros is what the addon uses, not the absolute DPS.
"""
import argparse, itertools, math, random, statistics, sys

PARAMS = {
    "ap": 1100,              # attack power in cat form [U]
    "crit": 0.22,            # crit chance after the boss's level penalty [U]
    "crit_mult": 2.2,        # Predatory Strikes +20 % crit damage [F]
    "hit_miss": 0.05,        # special attack miss vs level 63 with some hit [U]
    "dodge": 0.065,          # dodge vs level 63; also from behind [C]
    "parry_front": 0.14,     # parry, only from the front [C]
    "white_miss": 0.08,      # [C]
    "glance": 0.40, "glance_mult": 0.75,   # [C]
    "tick_energy": 20, "tick_s": 2.0,      # [C, Forever not confirmed]
    "gcd": 1.0,              # cat GCD [C]
    "swing_s": 1.0,          # cat swing [F]
    "ooc_chance": 0.06,      # Omen of Clarity per landed melee hit [U]
    "shred_cost": 42, "claw_cost": 40, "rake_cost": 35, "rip_cost": 30, "fb_cost": 35,  # [C] with talents
    "shred_pct": 2.00, "shred_flat": 140,  # Shred 200 % [F], flat [U]
    "claw_pct": 1.40, "claw_flat": 115,    # Claw 140 % [F], flat [C]
    "savage_fury": 1.10,     # +10 % Shred/Claw/Rake [F]
    "rend_tear": 0.15,       # Shred/Claw vs a bleeding target [F, top rank]
    "rake_init": 115, "rake_dot": 420, "rake_ticks": 3, "rake_tick_s": 3.0,  # +25 % [F] on [C]
    "rip_per_cp": 270, "rip_ap_per_cp": 0.048, "rip_ticks": 6, "rip_tick_s": 2.0,  # [C]+25 % [F]
    "fb_per_cp": 120, "fb_ap_per_cp": 0.03, "fb_per_energy": 3.1, "fb_free_energy": 20,  # [C]+25 %, Predatory Discipline [U]
    "fb_extra_max": 30,
    "pounce_cost": 50, "pounce_dot": 340,  # Pounce rank 1: 270 over 18 s [C], +25 % [F]
    "ff_bonus": 0.06,        # Faerie Fire armour → physical damage [U]
    "ff_dur": 40.0, "ff_cd": 6.0,          # free, cd 6 s [F]
    "blood_frenzy": 1.0,     # chance a crit builder gives an extra point [F]
    "press_s": 1 / 6,        # Moonlight key held down: about six presses a second
    "react_s": 0.0,
}

BUILDERS = ("Shred", "Claw", "Rake")


class Fight:
    def __init__(self, p, rng, behind, length=None, hp=None, energy=100.0):
        self.p, self.rng, self.behind = p, rng, behind
        self.length, self.hp = length, hp
        self.t = 0.0
        self.energy = energy
        self.cp = 0
        self.gcd = 0.0
        self.next_tick = rng.random() * p["tick_s"]
        self.next_swing = 0.0
        self.ooc = False
        self.ff_until = -1.0
        self.ff_ready = 0.0
        self.dmg = 0.0
        self.dots = {}          # name -> (start, per_tick, ticks, interval)
        self.dot_dmg = 0.0
        self.casts = {}
        self.fin_cp = []

    # ---- bleeds
    def dot_left(self, name):
        d = self.dots.get(name)
        if not d: return 0.0
        end = d[0] + d[2] * d[3]
        return max(0.0, end - self.t)

    def _settle(self, name, now):
        d = self.dots.pop(name, None)
        if not d: return
        start, per, n, iv = d
        done = min(n, int((now - start) / iv + 1e-9))
        self.dot_dmg += per * done

    def bleeding(self):
        return self.dot_left("Rip") > 0 or self.dot_left("Rake") > 0

    # ---- rolls
    def roll(self, yellow=True):
        p, r = self.p, self.rng.random()
        miss = p["hit_miss"] if yellow else p["white_miss"]
        parry = 0.0 if self.behind else p["parry_front"]
        if r < miss: return "miss"
        r -= miss
        if r < p["dodge"]: return "dodge"
        r -= p["dodge"]
        if r < parry: return "parry"
        r -= parry
        if not yellow:
            if r < p["glance"]: return "glance"
            r -= p["glance"]
        if r < p["crit"]: return "crit"
        return "hit"

    def weapon(self):
        return 54 + self.p["ap"] / 14.0

    def phys_mult(self):
        return 1.0 + (self.p["ff_bonus"] if self.ff_until > self.t else 0.0)

    def landed(self):
        if self.rng.random() < self.p["ooc_chance"]: self.ooc = True

    # ---- time
    def advance(self, to):
        p = self.p
        while True:
            nxt = min(self.next_tick, self.next_swing, to)
            self.t = nxt
            if nxt == self.next_tick and nxt <= to:
                self.energy = min(100.0, self.energy + p["tick_energy"])
                self.next_tick += p["tick_s"]
                continue
            if nxt == self.next_swing and nxt <= to:
                self.swing()
                self.next_swing += p["swing_s"]
                continue
            break

    def swing(self):
        o = self.roll(yellow=False)
        if o in ("miss", "dodge", "parry"): return
        d = self.weapon() * self.phys_mult()
        if o == "glance": d *= self.p["glance_mult"]
        if o == "crit": d *= self.p["crit_mult"] - 0.2
        self.dmg += d
        self.landed()

    def total(self):
        for n in list(self.dots): self._settle(n, self.t)
        return self.dmg + self.dot_dmg

    def alive(self):
        if self.hp is None: return True
        live = self.dmg + self.dot_dmg + sum(d[1] * min(d[2], int((self.t - d[0]) / d[3] + 1e-9)) for d in self.dots.values())
        return live < self.hp

    # ---- casting. Returns True when the spell went off (the sequence moves on).
    def cost(self, name):
        p = self.p
        c = {"Shred": p["shred_cost"], "Claw": p["claw_cost"], "Rake": p["rake_cost"],
             "Rip": p["rip_cost"], "Ferocious Bite": p["fb_cost"], "Faerie Fire": 0,
             "Pounce": p["pounce_cost"]}[name]
        return 0 if (self.ooc and c > 0) else c

    def can(self, name):
        if self.t + 1e-9 < self.gcd: return False
        if name == "Shred" and not self.behind: return False
        if name == "Faerie Fire": return self.t + 1e-9 >= self.ff_ready
        return self.energy + 1e-9 >= self.cost(name)

    def cast(self, name):
        if not self.can(name): return False
        p = self.p
        self.casts[name] = self.casts.get(name, 0) + 1
        self.gcd = self.t + p["gcd"]
        if name == "Faerie Fire":
            self.ff_until, self.ff_ready = self.t + p["ff_dur"], self.t + p["ff_cd"]
            return True
        c = self.cost(name)
        free = self.ooc and c == 0
        self.ooc = False
        self.energy -= c
        o = self.roll()
        if o in ("miss", "dodge", "parry"):
            return True
        crit = o == "crit"
        cm = p["crit_mult"] if crit else 1.0
        self.landed()
        if name == "Pounce":      # a bleed that cannot crit, one combo point
            self.cp = min(5, self.cp + 1)
            self.dots["Pounce"] = (self.t, (p["pounce_dot"] + 0.18 * p["ap"]) / 6, 6, 3.0)
            return True
        if name in BUILDERS:
            gain = 1 + (1 if crit and self.rng.random() < p["blood_frenzy"] else 0)
            self.cp = min(5, self.cp + gain)
            if name == "Rake":
                self.dmg += p["rake_init"] * p["savage_fury"] * cm
                self._settle("Rake", self.t)
                total = p["rake_dot"] + 0.06 * p["ap"]
                self.dots["Rake"] = (self.t, total / p["rake_ticks"], p["rake_ticks"], p["rake_tick_s"])
            else:
                pct, flat = (p["shred_pct"], p["shred_flat"]) if name == "Shred" else (p["claw_pct"], p["claw_flat"])
                d = (pct * self.weapon() + flat) * p["savage_fury"] * self.phys_mult() * cm
                if self.bleeding(): d *= 1 + p["rend_tear"]
                self.dmg += d
            return True
        cp = self.cp
        self.fin_cp.append(cp)
        if cp == 0:
            return True
        self.cp = 0
        if name == "Rip":
            self._settle("Rip", self.t)
            total = cp * (p["rip_per_cp"] + p["rip_ap_per_cp"] * p["ap"])
            self.dots["Rip"] = (self.t, total / p["rip_ticks"], p["rip_ticks"], p["rip_tick_s"])
        else:  # Ferocious Bite eats up to 30 extra energy
            extra = 0 if free else min(p["fb_extra_max"], max(0.0, self.energy))
            self.energy -= extra
            d = cp * (p["fb_per_cp"] + p["fb_ap_per_cp"] * p["ap"]) + (extra + p["fb_free_energy"]) * p["fb_per_energy"]
            self.dmg += d * self.phys_mult() * cm
        return True


# ---------------------------------------------------------------- policies

class Sequence:
    """A /castsequence held down: a step that fails stops the press and the
    sequence stays on it; one that goes off (hit, miss or dodge) moves on."""

    def __init__(self, steps, name=None):
        self.steps, self.i = list(steps), 0
        self.name = name or ", ".join(steps)

    def press(self, f):
        if f.cast(self.steps[self.i]):
            self.i = (self.i + 1) % len(self.steps)


class Spam:
    def __init__(self, spell): self.spell, self.name = spell, spell + " only"
    def press(self, f): f.cast(self.spell)


class Optimal:
    """The guides' priority (Method, Warcraft Tavern; Mono Cat) with full
    knowledge. pool: wait for energy before a Bite as the guides say."""

    def __init__(self, solo=False, pool=True, bite=True):
        self.solo, self.pool, self.bite = solo, pool, bite
        self.name = "optimal" + (" solo" if solo else "") + ("" if bite else " no bite")

    def press(self, f):
        b = "Shred" if f.behind else "Claw"
        if f.ff_until - f.t < 1.0 and f.can("Faerie Fire") and not self.solo:
            f.cast("Faerie Fire"); return
        long = f.hp is None or f.hp > 2500
        if f.cp >= 5 or (f.cp >= 4 and f.dot_left("Rip") == 0):
            if long and f.dot_left("Rip") == 0:
                f.cast("Rip"); return
            if not self.bite and long:
                if f.ooc: f.cast(b)
                return
            need = 35 + (30 if self.pool and not f.ooc else 0)
            if f.energy >= need or f.ooc or not self.pool or not long:
                f.cast("Ferocious Bite")
            return
        if f.ooc:
            f.cast(b); return
        if long and f.dot_left("Rake") == 0 and not self.solo:
            f.cast("Rake"); return
        f.cast(b)


# ---------------------------------------------------------------- scenarios

SCENARIOS = {
    "boss_behind": dict(behind=True, length=180.0, desc="group/raid boss, 3 min, behind"),
    "boss_front": dict(behind=False, length=180.0, desc="boss from the front (solo elite, off-tank)"),
    "solo_mob": dict(behind=False, hp=4200, desc="solo level 60 mob, from the front, 4200 HP"),
}


def run(policy_factory, scen, p, runs, seed):
    out = []
    for k in range(runs):
        rng = random.Random(seed * 100003 + k)
        s = SCENARIOS[scen]
        f = Fight(p, rng, s["behind"], length=s.get("length"), hp=s.get("hp"))
        pol = policy_factory()
        t = 0.0
        limit = s.get("length", 120.0)
        while t < limit:
            f.advance(t)
            if not f.alive(): break
            pol.press(f)
            t += p["press_s"]
        f.advance(min(t, limit))
        total = f.total()
        out.append(dict(dps=total / max(f.t, 1e-6), time=f.t, casts=dict(f.casts),
                        cp=(statistics.mean(f.fin_cp) if f.fin_cp else 0)))
    return out


def summary(res):
    d = [r["dps"] for r in res]
    tm = [r["time"] for r in res]
    m = statistics.mean(d)
    se = statistics.stdev(d) / math.sqrt(len(d)) if len(d) > 1 else 0
    return m, se, statistics.mean(tm), statistics.mean(r["cp"] for r in res)


CURRENT = {
    # F as built by Logic.BuildMacros at level 60 (Claw, three per round)
    "F now": ["Faerie Fire", "Rake", "Claw", "Claw", "Claw", "Rip", "Claw", "Claw", "Claw", "Ferocious Bite"],
    # the A/B plan "bite" in Logic.lua
    "F bite plan": ["Rake", "Claw", "Claw", "Claw", "Rip", "Claw", "Claw", "Claw", "Claw", "Ferocious Bite"],
}


def candidates(builder, ff=True):
    """Castsequence shapes to try: [FF] Rake, a builders, Rip, b builders,
    finisher [, c builders, finisher]."""
    head = ["Faerie Fire"] if ff else []
    for a, b in itertools.product(range(2, 6), range(2, 7)):
        for fin2 in ("Ferocious Bite", "Rip"):
            yield head + ["Rake"] + [builder] * a + ["Rip"] + [builder] * b + [fin2]
            for c in range(2, 6):
                yield head + ["Rake"] + [builder] * a + ["Rip"] + [builder] * b + [fin2] + [builder] * c + ["Ferocious Bite"]
    for a in range(3, 7):
        yield head + [builder] * a + ["Ferocious Bite"]
        yield head + ["Rake"] + [builder] * a + ["Ferocious Bite"]
        yield head + ["Rake"] + [builder] * a + ["Rip"]


def macro_len(steps):
    return len("/castsequence [form:3,nostealth] reset=target " + ", ".join(
        "Faerie Fire (Feral)()" if s == "Faerie Fire" else s for s in steps))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--runs", type=int, default=200)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--search", action="store_true", help="search the best castsequence per scenario")
    ap.add_argument("--scenario", action="append")
    ap.add_argument("--set", action="append", default=[], help="name=value to override PARAMS")
    ap.add_argument("--top", type=int, default=8)
    a = ap.parse_args(argv)
    p = dict(PARAMS)
    for kv in a.set:
        k, v = kv.split("=", 1)
        if k not in p: sys.exit("unknown parameter " + k)
        p[k] = float(v)
    scens = a.scenario or list(SCENARIOS)
    for sc in scens:
        s = SCENARIOS[sc]
        b = "Shred" if s["behind"] else "Claw"
        print(f"\n== {sc}: {s['desc']}")
        rows = []
        pols = {
            "optimal": lambda: Optimal(),
            "optimal no pool": lambda: Optimal(pool=False),
            "optimal solo": lambda: Optimal(solo=True),
            "Shred only (Ctrl+F now)": lambda: Spam("Shred"),
        }
        for k, steps in CURRENT.items():
            pols[k] = (lambda st=steps: Sequence(st))
        for name, fac in pols.items():
            m, se, tm, cp = summary(run(fac, sc, p, a.runs, a.seed))
            rows.append((name, m, se, tm, cp))
        best = max(r[1] for r in rows)
        if a.search:
            found = []
            seen = set()
            for steps in itertools.chain(candidates(b, True), candidates(b, False)):
                key = tuple(steps)
                if key in seen: continue
                seen.add(key)
                if macro_len(steps) > 200: continue
                m, se, tm, cp = summary(run(lambda st=steps: Sequence(st), sc, p, max(40, a.runs // 4), a.seed))
                found.append((m, steps))
            found.sort(reverse=True)
            for m0, steps in found[:a.top]:
                m, se, tm, cp = summary(run(lambda st=steps: Sequence(st), sc, p, a.runs, a.seed + 7))
                rows.append(("seq: " + ", ".join(x.replace("Ferocious Bite", "FB").replace("Faerie Fire", "FF") for x in steps), m, se, tm, cp))
            best = max(r[1] for r in rows)
        rows.sort(key=lambda r: -r[1])
        for name, m, se, tm, cp in rows:
            extra = f"  ttk {tm:5.1f}s" if s.get("hp") else ""
            print(f"  {m:7.1f} ±{se:4.1f}  {100 * m / best:5.1f}%  fin cp {cp:3.1f}{extra}  {name}")


if __name__ == "__main__":
    main()
