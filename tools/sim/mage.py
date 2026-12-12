#!/usr/bin/env python3
"""Level 60 mage simulator (fire and frost) for OneKey Forever.

What one key does when held (a /castsequence that waits on a step it
cannot cast) against a priority that knows every buff and debuff.

    python3 tools/sim/mage.py               # fire and frost, every policy
    python3 tools/sim/mage.py --search      # best Scorch/Fireball sequence

Numbers: Classic 1.12 ranks [C] with the Forever changes the guides name
[F]; guesses [U]. Mana is not modelled (a 3 min boss with Evocation and a
gem). Fix PARAMS once the tooltips are read; the ranking is what counts.
"""
import argparse, math, random, statistics, sys

PARAMS = {
    "sp": 500,             # spell power [U]
    "hit": 0.94,           # vs level 63 with talents and gear [U]
    "crit_fire": 0.21,     # Critical Mass +6 % [F]
    "crit_frost": 0.15,
    "crit_mult": 1.5, "crit_mult_frost": 2.0,  # Ice Shards [C]
    "gcd": 1.5,
    "lag": 0.05,           # key held at ~6 presses a second: the next cast starts this much late on average
    # fire
    "fireball": 638, "fireball_coef": 1.0, "fireball_cast": 3.0, "fireball_dot": 84,   # r12 [C], Improved Fireball
    "scorch": 258, "scorch_coef": 0.428, "scorch_cast": 1.5,                          # r7 [C]
    "fire_power": 0.10,    # [C]
    "imp_scorch": 0.03, "imp_scorch_stacks": 5, "imp_scorch_dur": 30.0,  # own spells only in Forever [F]
    "ignite": 0.40,        # of a fire crit, as a DoT, per mage [F]
    "pyro": 803, "pyro_coef": 1.0, "pyro_cast": 6.0, "pyro_dot": 268, "heating_per_stack": 0.25,  # Heating Up [F]
    "frostbolt": 535, "frostbolt_coef": 0.814, "frostbolt_cast_fire": 3.0, "frostbolt_cast": 2.5,
    # frost
    "piercing": 0.06,      # Piercing Ice [C]
    "fof_chance": 0.15,    # Fingers of Frost per Frostbolt [F, chance U]
    "fof_charges": 2,
    "icelance": 196, "icelance_coef": 0.143, "icelance_frozen": 4.0,  # +300 % to frozen [F]
    "shatter": 0.50,       # crit chance to frozen [C]
    "hud_react": 0.6,      # seconds from the HUD hint to the other key [U]
}


class Mage:
    def __init__(self, p, rng, spec, length=180.0):
        self.p, self.rng, self.spec, self.length = p, rng, spec, length
        self.t = 0.0
        self.dmg = 0.0
        self.scorch_stacks, self.scorch_until = 0, -1.0
        self.heating = 0
        self.fof = 0
        self.fof_at = -1.0
        self.casts = {}

    def stacks(self):
        return self.scorch_stacks if self.scorch_until > self.t else 0

    def fire_mult(self):
        return (1 + self.p["fire_power"]) * (1 + self.p["imp_scorch"] * self.stacks())

    def cast(self, name):
        """Casts name now; time moves on by its cast time. Returns the damage."""
        p = self.p
        self.casts[name] = self.casts.get(name, 0) + 1
        fire = name in ("Fireball", "Scorch", "Pyroblast")
        if name == "Fireball":
            ct, base, coef = p["fireball_cast"], p["fireball"], p["fireball_coef"]
        elif name == "Scorch":
            ct, base, coef = p["scorch_cast"], p["scorch"], p["scorch_coef"]
        elif name == "Pyroblast":
            ct = p["pyro_cast"] * max(0.0, 1 - p["heating_per_stack"] * self.heating)
            base, coef = p["pyro"], p["pyro_coef"]
            self.heating = 0
        elif name == "Frostbolt":
            ct = p["frostbolt_cast"] if self.spec == "frost" else p["frostbolt_cast_fire"]
            base, coef = p["frostbolt"], p["frostbolt_coef"]
        elif name == "Ice Lance":
            ct, base, coef = 0.0, p["icelance"], p["icelance_coef"]
        ct = max(ct, p["gcd"]) + p["lag"]
        self.t += ct
        if self.t > self.length:
            return
        frozen = False
        if self.spec == "frost" and name in ("Frostbolt", "Ice Lance") and self.fof > 0:
            frozen, self.fof = True, self.fof - 1
        if self.rng.random() >= p["hit"]:
            return
        d = base + coef * p["sp"]
        if fire:
            d *= self.fire_mult()
            crit = self.rng.random() < p["crit_fire"]
        else:
            if self.spec == "frost": d *= 1 + p["piercing"]
            crit = self.rng.random() < (p["crit_frost"] + (p["shatter"] if frozen else 0))
            if name == "Ice Lance" and frozen: d *= p["icelance_frozen"]
        if crit:
            d *= p["crit_mult"] if fire else (p["crit_mult_frost"] if self.spec == "frost" else p["crit_mult"])
            if fire:
                d *= 1 + p["ignite"]
                self.heating = min(3, self.heating + 1)
        self.dmg += d
        if name == "Fireball": self.dmg += p["fireball_dot"] * self.fire_mult()
        if name == "Pyroblast": self.dmg += p["pyro_dot"] * self.fire_mult()
        if name == "Scorch":
            self.scorch_stacks = min(p["imp_scorch_stacks"], self.stacks() + 1)
            self.scorch_until = self.t + p["imp_scorch_dur"]
        if name == "Frostbolt" and self.spec == "frost" and self.rng.random() < p["fof_chance"]:
            self.fof, self.fof_at = p["fof_charges"], self.t


# ---------------------------------------------------------------- policies

class Seq:
    def __init__(self, steps): self.steps, self.i, self.name = steps, 0, ", ".join(steps)
    def next(self, m):
        s = self.steps[self.i]
        self.i = (self.i + 1) % len(self.steps)
        return s


class FireOptimal:
    name = "fire optimal (Scorch x5, Fireball, Scorch before it ends, Pyroblast on 3 Heating Up)"
    def __init__(self, pyro=True): self.pyro = pyro
    def next(self, m):
        if m.stacks() < 5 or m.scorch_until - m.t < 4.6: return "Scorch"
        if self.pyro and m.heating >= 3: return "Pyroblast"
        return "Fireball"


class FrostOptimal:
    name = "frost optimal (Ice Lance on a Fingers of Frost charge)"
    def next(self, m):
        if m.fof == 1: return "Ice Lance"
        return "Frostbolt"


class FrostGlow:
    """An idea, not in the addon: if the game's glow on Ice Lance (Fingers
    of Frost) could be read in a fight, the HUD would name a key that is
    Ice Lance first; the player gets there hud_react seconds later."""
    name = "idea: Ice Lance on the Fingers of Frost glow"
    def next(self, m):
        if m.fof > 0 and m.t - m.fof_at >= m.p["hud_react"]:
            return "Ice Lance"
        return "Frostbolt"


def run(spec, fac, p, runs, seed, length=180.0):
    out = []
    for k in range(runs):
        m = Mage(p, random.Random(seed * 7919 + k), spec, length)
        pol = fac()
        while m.t < length:
            m.cast(pol.next(m))
        out.append(m.dmg / length)
    return statistics.mean(out), statistics.stdev(out) / math.sqrt(runs)


def fire_candidates():
    for k in range(3, 11):
        yield ["Scorch"] * 5 + ["Fireball"] * k
    for k in range(5, 10):
        for n in range(1, 4):
            yield ["Scorch"] * 5 + (["Fireball"] * k + ["Scorch"]) * n
    for k in range(2, 6):
        yield ["Scorch"] + ["Fireball"] * k


def text_len(steps):
    return len("/castsequence [harm,nodead] reset=target " + ", ".join(steps))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--runs", type=int, default=300)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--search", action="store_true")
    ap.add_argument("--set", action="append", default=[])
    a = ap.parse_args(argv)
    p = dict(PARAMS)
    for kv in a.set:
        k, v = kv.split("=", 1)
        if k not in p: sys.exit("unknown parameter " + k)
        p[k] = float(v)
    for spec, pols in (
        ("fire", {"Frostbolt only (F now, fire talents)": lambda: Seq(["Frostbolt"]),
                  "Fireball only": lambda: Seq(["Fireball"]),
                  "fire optimal": lambda: FireOptimal(),
                  "fire optimal, no Pyroblast": lambda: FireOptimal(pyro=False)}),
        ("frost", {"Frostbolt only": lambda: Seq(["Frostbolt"]),
                   "frost optimal": lambda: FrostOptimal(),
                   "idea: Ice Lance on the glow": lambda: FrostGlow()})):
        rows = [(n,) + run(spec, f, p, a.runs, a.seed) for n, f in pols.items()]
        if spec == "fire" and a.search:
            found = []
            for steps in fire_candidates():
                if text_len(steps) > 230: continue
                found.append((run(spec, lambda s=steps: Seq(s), p, max(60, a.runs // 3), a.seed)[0], steps))
            found.sort(reverse=True)
            for _, steps in found[:6]:
                short = ", ".join(steps).replace("Scorch", "Sc").replace("Fireball", "FB")
                rows.append(("seq: " + short, *run(spec, lambda s=steps: Seq(s), p, a.runs, a.seed + 3)))
        best = max(r[1] for r in rows)
        print("\n== %s, boss 3 min" % spec)
        for n, m, se in sorted(rows, key=lambda r: -r[1]):
            print(f"  {m:7.1f} ±{se:4.1f}  {100 * m / best:5.1f}%  {n}")


if __name__ == "__main__":
    main()
